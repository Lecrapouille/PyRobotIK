// SPDX-License-Identifier: GPL-3.0-or-later OR LicenseRef-RobotIK-Commercial
// Copyright (c) 2020-2026 Quentin Quadrat
//
// This file is part of PyRobotIK. It is available under the GNU GPL v3 or,
// for users who cannot use the GPL, under a commercial license.
// See LICENSING.md for details.

// ****************************************************************************
//! @file robotik_c.cpp
//! The native part of PyRobotIK: a C interface over the façades of RobotIK
//! (StandaloneRobot, StandaloneSimulation, EnvironmentPool), loaded from
//! Python with ctypes (pyrobotik/_native.py).
//!
//! Why C and ctypes, not a Python extension: the library needs neither the
//! headers of Python nor a build per version of Python, and a change of
//! the C++ classes of RobotIK stays behind these few functions.
//!
//! @par Contract
//! - Promises: no C++ exception crosses this interface. A function that can
//!   fail returns a negative number (or null) and keeps the message for
//!   @c rk_last_error, per thread.
//! - Expects: the handles come from the @c *_open functions of this file and
//!   are closed once. Not thread-safe per handle, except the pool, whose
//!   threads are its own.
// ****************************************************************************

#include "RobotIK/Autonomy/Planning/Pddl.hpp"
#include "RobotIK/Simulation/Learning/Environment.hpp"
#include "RobotIK/Simulation/Package/StandaloneSimulation.hpp"
#include "RobotIK/Simulation/Scenario/Assertions.hpp"
#include "RobotIK/Simulation/Scene/StandaloneRobot.hpp"

#include <nlohmann/json.hpp>

#include <cmath>
#include <cstdint>
#include <cstring>
#include <exception>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#define RK_API extern "C" __attribute__((visibility("default")))

namespace {

thread_local std::string t_error;

//! Runs @p p_body; an exception becomes the message of rk_last_error and the
//! value @p p_failed.
template <class T, class F>
T guarded(T p_failed, F&& p_body)
{
    try
    {
        t_error.clear();
        return p_body();
    }
    catch (std::exception const& e)
    {
        t_error = e.what();
    }
    catch (...)
    {
        t_error = "unknown C++ exception";
    }
    return p_failed;
}

[[noreturn]] void fail(std::string p_message)
{
    throw std::runtime_error(std::move(p_message));
}

template <class T>
T take(robotik::Result<T>&& p_result)
{
    if (!p_result)
    {
        fail(p_result.error());
    }
    return p_result.take();
}

void writePose(robotik::Pose const& p_pose, double* p_out)
{
    p_out[0] = p_pose.position.x;
    p_out[1] = p_pose.position.y;
    p_out[2] = p_pose.position.z;
    p_out[3] = p_pose.rotation.w;
    p_out[4] = p_pose.rotation.x;
    p_out[5] = p_pose.rotation.y;
    p_out[6] = p_pose.rotation.z;
}

robotik::Pose readPose(double const* p_in)
{
    robotik::Pose pose;
    pose.position.x = p_in[0];
    pose.position.y = p_in[1];
    pose.position.z = p_in[2];
    pose.rotation = { p_in[3], p_in[4], p_in[5], p_in[6] };
    return pose;
}

//! The posture of every joint of @p p_joints from an array in JointId order.
robotik::JointPosture postureOf(robotik::JointSet const& p_joints,
                                double const* p_values)
{
    robotik::JointPosture posture;
    for (robotik::JointId i = 0; i < p_joints.countJoints(); ++i)
    {
        if (std::isnan(p_values[i]))
        {
            continue; // a joint not given keeps its measure
        }
        if (p_joints.isPrismatic(i))
        {
            posture.lengths[p_joints.getName(i)] = robotik::Length(p_values[i]);
        }
        else
        {
            posture.angles[p_joints.getName(i)] = robotik::Radians(p_values[i]);
        }
    }
    return posture;
}

robotik::JointSet& jointsOf(robotik::Robot& p_robot)
{
    return p_robot.getJoints();
}

nlohmann::json checksOf(std::vector<robotik::Check> const& p_checks)
{
    nlohmann::json checks = nlohmann::json::array();
    for (robotik::Check const& c : p_checks)
    {
        checks.push_back({ { "name", c.text },
                           { "phase", robotik::toString(c.phase) },
                           { "verdict", robotik::toString(c.verdict) },
                           { "ok", c.holds },
                           { "value", c.value },
                           { "expected", c.expected },
                           { "time", c.time.value() },
                           { "detail", c.detail } });
    }
    return checks;
}

// ============================================================================
// One robot
// ============================================================================

//! Opens a scenario with the library of its package. @p p_plugins names the
//! folder of the packages (lib/robotik/plugins of the build): RobotIK looks
//! for it next to the program, which is Python here.
robotik::Result<robotik::StandaloneSimulation> openScenario(char const* p_file, char const* p_plugins)
{
    robotik::StandaloneSimulation::PluginSetup setup;
    if (p_plugins != nullptr && *p_plugins != '\0')
    {
        setup.plugins = p_plugins;
    }
    return robotik::StandaloneSimulation::openPlugin(p_file, std::move(setup));
}

struct RobotHandle
{
    robotik::StandaloneRobot standalone;
    robotik::Robot& robot() { return standalone.robot(); }
};

// ============================================================================
// A scenario played in this process (StandaloneSimulation)
// ============================================================================

struct SimulationHandle
{
    robotik::StandaloneSimulation standalone;
    std::string text; //!< Keeps the last text returned to the caller.

    robotik::Simulation& simulation() { return standalone.simulation(); }
    robotik::Robot& robot()
    {
        return simulation().mission().team().robot();
    }
};

// ============================================================================
// A scenario as an environment of reinforcement learning
// ============================================================================

//! What the generic environment reads and rewards, the same for every copy.
struct LearningSpec
{
    std::string file;
    std::string plugins;                   //!< Folder of the plugin packages.
    std::string robot;                     //!< Empty: the only robot.
    std::vector<std::string> observations; //!< Conditions added to the joints.
    std::vector<std::string> rewards;      //!< Conditions, summed with weights.
    std::vector<double> weights;
    double success = 0.0;   //!< Reward added when the scenario passes.
    double failure = 0.0;   //!< Reward added when it fails.
    double control = 0.05;  //!< s between two actions.
    double physics = 0.01;  //!< s of one physics step.
    std::uint32_t max_steps = 0;
};

//! One scenario file as an environment: the action is the target of every
//! joint of the robot, the observation the positions and speeds of the
//! joints then the value of each observed condition, the reward the
//! weighted sum of the reward conditions. The episode ends with the
//! scenario (success when it passed) or after max_steps (time limit).
class ScenarioEnvironment final: public robotik::Environment
{
public:
    explicit ScenarioEnvironment(LearningSpec const& p_spec)
        : m_spec(p_spec),
          m_standalone(take(openScenario(p_spec.file.c_str(), p_spec.plugins.c_str())))
    {
        m_joints = jointsOf(robot()).countJoints();
    }

    std::size_t observationSize() const override
    {
        return 2U * m_joints + m_spec.observations.size();
    }

    std::size_t actionSize() const override
    {
        return m_joints;
    }

    void reset(robotik::Seed p_seed, std::span<float> p_observation) override
    {
        m_standalone.simulation().reset(p_seed);
        m_steps = 0;
        observe(p_observation);
    }

    robotik::StepResult step(std::span<float const> p_action,
                             std::span<float> p_observation) override
    {
        robotik::Simulation& sim = m_standalone.simulation();
        robotik::JointSet& joints = jointsOf(robot());
        for (robotik::JointId i = 0; i < m_joints; ++i)
        {
            joints.moveTo(i, static_cast<double>(p_action[i]));
        }
        int const substeps = std::max(1, static_cast<int>(std::lround(m_spec.control / m_spec.physics)));
        for (int k = 0; k < substeps && !sim.finished(); ++k)
        {
            sim.step(robotik::Seconds(m_spec.physics));
        }
        ++m_steps;
        observe(p_observation);

        robotik::StepResult result;
        double reward = 0.0;
        for (std::size_t r = 0; r < m_spec.rewards.size(); ++r)
        {
            robotik::Evaluation const e = sim.evaluate(m_spec.rewards[r]);
            reward += m_spec.weights[r] * (e.known ? e.value : 0.0);
        }
        if (sim.finished())
        {
            bool const passed = sim.passed();
            reward += passed ? m_spec.success : m_spec.failure;
            result.end = passed ? robotik::EpisodeEnd::Success : robotik::EpisodeEnd::Failure;
        }
        else if (m_spec.max_steps > 0U && m_steps >= m_spec.max_steps)
        {
            result.end = robotik::EpisodeEnd::TimeLimit;
        }
        result.reward = static_cast<float>(reward);
        return result;
    }

    robotik::Simulation& simulation() { return m_standalone.simulation(); }

private:
    robotik::Robot& robot()
    {
        robotik::RobotTeam& team = m_standalone.simulation().mission().team();
        return m_spec.robot.empty() ? team.robot() : team.requireRobot(m_spec.robot);
    }

    void observe(std::span<float> p_observation)
    {
        robotik::JointSet const& joints = jointsOf(robot());
        auto const positions = joints.getPositions();
        auto const velocities = joints.getVelocities();
        for (std::size_t i = 0; i < m_joints; ++i)
        {
            p_observation[i] = static_cast<float>(positions[i]);
            p_observation[m_joints + i] = static_cast<float>(velocities[i]);
        }
        for (std::size_t o = 0; o < m_spec.observations.size(); ++o)
        {
            robotik::Evaluation const e = m_standalone.simulation().evaluate(m_spec.observations[o]);
            p_observation[2U * m_joints + o] = static_cast<float>(e.known ? e.value : 0.0);
        }
    }

    LearningSpec m_spec;
    robotik::StandaloneSimulation m_standalone;
    std::size_t m_joints = 0;
    std::uint32_t m_steps = 0;
};

struct PoolHandle
{
    LearningSpec spec;
    std::unique_ptr<robotik::EnvironmentPool> pool;
    std::vector<std::uint8_t> ends; //!< EpisodeEnd of each environment at the last step.
    std::size_t seen = 0;           //!< Episodes already read.
};

std::vector<std::string> split(char const* p_lines)
{
    std::vector<std::string> out;
    if (p_lines == nullptr)
    {
        return out;
    }
    std::string const text(p_lines);
    std::size_t start = 0;
    while (start < text.size())
    {
        std::size_t const end = text.find('\n', start);
        std::string const line = text.substr(start, end == std::string::npos ? std::string::npos : end - start);
        if (!line.empty())
        {
            out.push_back(line);
        }
        if (end == std::string::npos)
        {
            break;
        }
        start = end + 1U;
    }
    return out;
}

} // namespace

// ============================================================================
// Errors
// ============================================================================

// -----------------------------------------------------------------------------
RK_API char const* rk_last_error()
{
    return t_error.c_str();
}

// ============================================================================
// Robot
// ============================================================================

// -----------------------------------------------------------------------------
RK_API void* rk_robot_open(char const* p_model, int p_physics, int p_floor, int p_floating)
{
    return guarded<void*>(nullptr, [&]() -> void* {
        robotik::StandaloneRobot::Setup setup;
        if (p_physics == 0)
        {
            setup.physics = std::nullopt;
        }
        else
        {
            setup.physics = robotik::MujocoOptions{ .floating_base = p_floating != 0,
                                                    .floor = p_floor != 0 };
        }
        return new RobotHandle{ take(robotik::StandaloneRobot::open(p_model, setup)) };
    });
}

// -----------------------------------------------------------------------------
RK_API void rk_robot_close(void* p_robot)
{
    delete static_cast<RobotHandle*>(p_robot);
}

// -----------------------------------------------------------------------------
RK_API int rk_robot_step(void* p_robot, double p_dt, int p_count)
{
    return guarded(-1, [&] {
        auto* h = static_cast<RobotHandle*>(p_robot);
        for (int i = 0; i < p_count; ++i)
        {
            h->standalone.runtime().step(robotik::Seconds(p_dt));
        }
        return 0;
    });
}

// -----------------------------------------------------------------------------
RK_API double rk_robot_time(void* p_robot)
{
    return static_cast<RobotHandle*>(p_robot)->standalone.runtime().getTime().value();
}

// -----------------------------------------------------------------------------
RK_API char const* rk_robot_name(void* p_robot)
{
    return static_cast<RobotHandle*>(p_robot)->robot().getName().c_str();
}

// -----------------------------------------------------------------------------
RK_API char const* rk_robot_tool(void* p_robot)
{
    return static_cast<RobotHandle*>(p_robot)->robot().getTool().c_str();
}

// ============================================================================
// Joints: of a robot opened alone (kind 0) or of the robot of a scenario (1)
// ============================================================================

namespace {
robotik::Robot& robotOf(void* p_handle, int p_kind)
{
    return p_kind == 0 ? static_cast<RobotHandle*>(p_handle)->robot()
                       : static_cast<SimulationHandle*>(p_handle)->robot();
}
} // namespace

// -----------------------------------------------------------------------------
RK_API int rk_joint_count(void* p_handle, int p_kind)
{
    return guarded(-1, [&] { return static_cast<int>(jointsOf(robotOf(p_handle, p_kind)).countJoints()); });
}

// -----------------------------------------------------------------------------
RK_API char const* rk_joint_name(void* p_handle, int p_kind, int p_id)
{
    return jointsOf(robotOf(p_handle, p_kind)).getName(static_cast<robotik::JointId>(p_id)).c_str();
}

// -----------------------------------------------------------------------------
//! out: prismatic, lower, upper, velocity, effort (5 values).
RK_API void rk_joint_info(void* p_handle, int p_kind, int p_id, double* p_out)
{
    robotik::JointSet const& joints = jointsOf(robotOf(p_handle, p_kind));
    auto const id = static_cast<robotik::JointId>(p_id);
    p_out[0] = joints.isPrismatic(id) ? 1.0 : 0.0;
    if (joints.isPrismatic(id))
    {
        auto const l = joints.getLimits(joints.requirePrismatic(id));
        p_out[1] = l.lower.value();
        p_out[2] = l.upper.value();
        p_out[3] = l.velocity.value();
        p_out[4] = l.effort.value();
    }
    else
    {
        auto const l = joints.getLimits(joints.requireRevolute(id));
        p_out[1] = l.lower.value();
        p_out[2] = l.upper.value();
        p_out[3] = l.velocity.value();
        p_out[4] = l.effort.value();
    }
}

// -----------------------------------------------------------------------------
//! out: positions, velocities, efforts, targets (4 rows of count values).
RK_API void rk_joint_state(void* p_handle, int p_kind, double* p_out)
{
    robotik::JointSet const& joints = jointsOf(robotOf(p_handle, p_kind));
    std::size_t const n = joints.countJoints();
    auto const p = joints.getPositions();
    auto const v = joints.getVelocities();
    auto const e = joints.getEfforts();
    for (std::size_t i = 0; i < n; ++i)
    {
        p_out[i] = p[i];
        p_out[n + i] = v[i];
        p_out[2U * n + i] = e[i];
        p_out[3U * n + i] = joints.getTarget(static_cast<robotik::JointId>(i));
    }
}

// -----------------------------------------------------------------------------
//! p_mode: 0 position, 1 velocity, 2 effort, 3 hold, 4 release.
RK_API int rk_joint_command(void* p_handle, int p_kind, int p_id, int p_mode, double p_value)
{
    return guarded(-1, [&] {
        robotik::JointSet& joints = jointsOf(robotOf(p_handle, p_kind));
        auto const id = static_cast<robotik::JointId>(p_id);
        switch (p_mode)
        {
            case 0: joints.moveTo(id, p_value); break;
            case 1: joints.spin(id, p_value); break;
            case 2: joints.push(id, p_value); break;
            case 3: joints.hold(id); break;
            case 4: joints.release(id); break;
            default: fail("unknown joint command");
        }
        return 0;
    });
}

// -----------------------------------------------------------------------------
RK_API int rk_joint_reached(void* p_handle, int p_kind, int p_id, double p_tolerance)
{
    return guarded(-1, [&] {
        robotik::JointSet const& joints = jointsOf(robotOf(p_handle, p_kind));
        return joints.hasReached(static_cast<robotik::JointId>(p_id), p_tolerance) ? 1 : 0;
    });
}

// -----------------------------------------------------------------------------
//! Pose of a frame: in the base frame of the robot (p_world 0) or in the
//! world (1); at the measured joints, or at @p p_joints (NaN: measured).
RK_API int rk_frame_pose(void* p_handle, int p_kind, char const* p_frame,
                         double const* p_joints, int p_world, double* p_out)
{
    return guarded(-1, [&] {
        robotik::Robot& robot = robotOf(p_handle, p_kind);
        if (p_joints != nullptr)
        {
            writePose(robot.requireFramePose(p_frame, postureOf(jointsOf(robot), p_joints)), p_out);
        }
        else if (p_world != 0)
        {
            writePose(robot.requireWorldPose(p_frame), p_out);
        }
        else
        {
            writePose(robot.requireFramePose(p_frame), p_out);
        }
        return 0;
    });
}

// -----------------------------------------------------------------------------
//! Inverse kinematics: 1 found (p_out holds a position per joint), 0 not
//! found, -1 error. p_goal: 0 whole pose, 1 position, 2 orientation.
//! p_seed: NaN for a joint that starts where it is measured, or null.
RK_API int rk_inverse_kinematics(void* p_handle, int p_kind, char const* p_frame,
                                 double const* p_target, int p_goal,
                                 double const* p_seed, double* p_out)
{
    return guarded(-1, [&] {
        robotik::Robot& robot = robotOf(p_handle, p_kind);
        auto const goal = static_cast<robotik::IkGoal>(p_goal);
        (void)robot.requireFramePose(p_frame); // an unknown frame is an error, not "out of reach"
        std::optional<std::vector<double>> const q =
            p_seed == nullptr
                ? robot.inverseKinematics(p_frame, readPose(p_target), goal)
                : robot.inverseKinematics(p_frame, readPose(p_target),
                                          postureOf(jointsOf(robot), p_seed), goal);
        if (!q)
        {
            return 0;
        }
        std::memcpy(p_out, q->data(), q->size() * sizeof(double));
        return 1;
    });
}

// ============================================================================
// Scenario played in this process
// ============================================================================

// -----------------------------------------------------------------------------
RK_API void* rk_simulation_open(char const* p_file, char const* p_plugins)
{
    return guarded<void*>(nullptr, [&]() -> void* {
        return new SimulationHandle{ take(openScenario(p_file, p_plugins)), {} };
    });
}

// -----------------------------------------------------------------------------
RK_API void rk_simulation_close(void* p_sim)
{
    delete static_cast<SimulationHandle*>(p_sim);
}

// -----------------------------------------------------------------------------
//! Starts again; p_seed < 0 keeps the seed of the scenario file.
RK_API int rk_simulation_reset(void* p_sim, long long p_seed)
{
    return guarded(-1, [&] {
        robotik::Simulation& sim = static_cast<SimulationHandle*>(p_sim)->simulation();
        if (p_seed < 0)
        {
            sim.reset();
        }
        else
        {
            sim.reset(robotik::Seed(static_cast<std::uint64_t>(p_seed)));
        }
        return 0;
    });
}

// -----------------------------------------------------------------------------
//! Steps @p p_count times by @p p_dt, or until the run ends; returns 1 when
//! it ended.
RK_API int rk_simulation_step(void* p_sim, double p_dt, int p_count)
{
    return guarded(-1, [&] {
        robotik::Simulation& sim = static_cast<SimulationHandle*>(p_sim)->simulation();
        for (int i = 0; i < p_count && !sim.finished(); ++i)
        {
            sim.step(robotik::Seconds(p_dt));
        }
        return sim.finished() ? 1 : 0;
    });
}

// -----------------------------------------------------------------------------
RK_API int rk_simulation_conclude(void* p_sim)
{
    return guarded(-1, [&] {
        static_cast<SimulationHandle*>(p_sim)->simulation().conclude();
        return 0;
    });
}

// -----------------------------------------------------------------------------
//! The state of the run as JSON: time, seed, outcome, finished, passed,
//! status of the controller, checks.
RK_API char const* rk_simulation_state(void* p_sim)
{
    return guarded<char const*>(nullptr, [&] {
        auto* h = static_cast<SimulationHandle*>(p_sim);
        robotik::Simulation& sim = h->simulation();
        char const* status = "IDLE";
        switch (sim.mission().status())
        {
            case robotik::Status::IDLE: status = "IDLE"; break;
            case robotik::Status::RUNNING: status = "RUNNING"; break;
            case robotik::Status::SUCCESS: status = "SUCCESS"; break;
            case robotik::Status::FAILURE: status = "FAILURE"; break;
        }
        nlohmann::json state = { { "scenario", sim.scenario().mission.id },
                                 { "time", sim.time().value() },
                                 { "seed", sim.seed().value },
                                 { "outcome", robotik::toString(sim.outcome()) },
                                 { "finished", sim.finished() },
                                 { "passed", sim.passed() },
                                 { "status", status },
                                 { "checks", checksOf(sim.checks()) } };
        h->text = state.dump();
        return h->text.c_str();
    });
}

// -----------------------------------------------------------------------------
//! The value of a condition now, as JSON: known, holds, value, detail.
RK_API char const* rk_simulation_evaluate(void* p_sim, char const* p_condition)
{
    return guarded<char const*>(nullptr, [&] {
        auto* h = static_cast<SimulationHandle*>(p_sim);
        // A condition that does not compile is an error, not a value unknown now.
        auto const compiled = robotik::compileCondition(
            p_condition, h->simulation().mission().vocabulary());
        if (!compiled)
        {
            throw std::runtime_error(compiled.error());
        }
        robotik::Evaluation const e = h->simulation().evaluate(p_condition);
        h->text = nlohmann::json{ { "known", e.known },
                                  { "holds", e.holds },
                                  { "value", e.value },
                                  { "expected", e.expected },
                                  { "detail", e.detail } }
                      .dump();
        return h->text.c_str();
    });
}

// -----------------------------------------------------------------------------
//! Asks the planner of the scenario to reach the goals (one PDDL literal per
//! line). Uses the domain and the facts of the `planner:` of the scenario.
RK_API int rk_simulation_achieve(void* p_sim, char const* p_goals)
{
    return guarded(-1, [&] {
        robotik::Simulation& sim = static_cast<SimulationHandle*>(p_sim)->simulation();
        std::optional<robotik::PlannerSpec> const& planned = sim.scenario().mission.controller.planner;
        if (!planned)
        {
            fail("the scenario has no planner (controller: { planner: { domain: ... } }): "
                 "achieve() needs its PDDL domain");
        }
        robotik::PlannerSpec spec = *planned;
        spec.goal.clear();
        spec.goal_pddl.clear();
        for (std::string const& line : split(p_goals))
        {
            spec.goal.push_back(take(robotik::parseLiteral(line)));
        }
        sim.mission().achieve(std::move(spec));
        return 0;
    });
}

// ============================================================================
// Reinforcement learning
// ============================================================================

// -----------------------------------------------------------------------------
//! A pool of @p p_count copies of a scenario as environments.
//! p_observe and p_rewards: conditions, one per line; p_weights: one per
//! reward condition. p_threads 0: one per core.
RK_API void* rk_pool_open(char const* p_file, char const* p_plugins, char const* p_robot, int p_count, int p_threads,
                          unsigned long long p_seed, char const* p_observe,
                          char const* p_rewards, double const* p_weights,
                          double p_success, double p_failure, double p_control,
                          double p_physics, int p_max_steps)
{
    return guarded<void*>(nullptr, [&]() -> void* {
        auto handle = std::make_unique<PoolHandle>();
        LearningSpec& spec = handle->spec;
        spec.file = p_file;
        spec.plugins = p_plugins == nullptr ? "" : p_plugins;
        spec.robot = p_robot == nullptr ? "" : p_robot;
        spec.observations = split(p_observe);
        spec.rewards = split(p_rewards);
        spec.weights.assign(p_weights, p_weights + spec.rewards.size());
        spec.success = p_success;
        spec.failure = p_failure;
        spec.control = p_control;
        spec.physics = p_physics;
        spec.max_steps = static_cast<std::uint32_t>(std::max(0, p_max_steps));
        LearningSpec const copy = spec;
        handle->pool = std::make_unique<robotik::EnvironmentPool>(
            static_cast<std::size_t>(p_count),
            [copy](std::size_t) { return std::make_unique<ScenarioEnvironment>(copy); },
            robotik::Seed(p_seed), static_cast<std::size_t>(std::max(0, p_threads)));
        handle->ends.assign(static_cast<std::size_t>(p_count), 0U);
        return handle.release();
    });
}

// -----------------------------------------------------------------------------
RK_API void rk_pool_close(void* p_pool)
{
    delete static_cast<PoolHandle*>(p_pool);
}

// -----------------------------------------------------------------------------
//! out: count, observation size, action size.
RK_API void rk_pool_sizes(void* p_pool, long long* p_out)
{
    robotik::EnvironmentPool& pool = *static_cast<PoolHandle*>(p_pool)->pool;
    p_out[0] = static_cast<long long>(pool.size());
    p_out[1] = static_cast<long long>(pool.observationSize());
    p_out[2] = static_cast<long long>(pool.actionSize());
}

// -----------------------------------------------------------------------------
//! The buffers of the pool, shared with numpy: actions (written by Python),
//! observations, rewards (float32), dones and ends (uint8).
RK_API void rk_pool_buffers(void* p_pool, float** p_actions, float const** p_observations,
                            float const** p_rewards, std::uint8_t const** p_dones,
                            std::uint8_t const** p_ends)
{
    auto* h = static_cast<PoolHandle*>(p_pool);
    *p_actions = h->pool->actions().data();
    *p_observations = h->pool->observations().data();
    *p_rewards = h->pool->rewards().data();
    *p_dones = h->pool->dones().data();
    *p_ends = h->ends.data();
}

// -----------------------------------------------------------------------------
RK_API int rk_pool_reset(void* p_pool)
{
    return guarded(-1, [&] {
        auto* h = static_cast<PoolHandle*>(p_pool);
        h->pool->reset();
        h->seen = h->pool->episodes().size();
        std::fill(h->ends.begin(), h->ends.end(), 0U);
        return 0;
    });
}

// -----------------------------------------------------------------------------
//! Steps every environment with its row of actions. ends[i] gets the
//! EpisodeEnd of the episode that environment i finished at this step.
RK_API int rk_pool_step(void* p_pool)
{
    return guarded(-1, [&] {
        auto* h = static_cast<PoolHandle*>(p_pool);
        h->pool->step();
        std::fill(h->ends.begin(), h->ends.end(), 0U);
        auto const episodes = h->pool->episodes();
        for (std::size_t k = h->seen; k < episodes.size(); ++k)
        {
            h->ends[episodes[k].environment] = static_cast<std::uint8_t>(episodes[k].end);
        }
        h->seen = episodes.size();
        return 0;
    });
}

// -----------------------------------------------------------------------------
//! The lowest and highest position of each joint of the environments.
RK_API void rk_pool_joint_limits(void* p_pool, double* p_lower, double* p_upper)
{
    auto* h = static_cast<PoolHandle*>(p_pool);
    auto& env = static_cast<ScenarioEnvironment&>(h->pool->environment(0));
    robotik::RobotTeam& team = env.simulation().mission().team();
    robotik::JointSet const& joints =
        h->spec.robot.empty() ? team.robot().getJoints() : team.requireRobot(h->spec.robot).getJoints();
    for (robotik::JointId i = 0; i < joints.countJoints(); ++i)
    {
        if (joints.isPrismatic(i))
        {
            auto const l = joints.getLimits(joints.requirePrismatic(i));
            p_lower[i] = l.lower.value();
            p_upper[i] = l.upper.value();
        }
        else
        {
            auto const l = joints.getLimits(joints.requireRevolute(i));
            p_lower[i] = l.lower.value();
            p_upper[i] = l.upper.value();
        }
    }
}

// -----------------------------------------------------------------------------
//! The names of the joints of the environments, one per line.
RK_API char const* rk_pool_joint_names(void* p_pool)
{
    return guarded<char const*>(nullptr, [&] {
        static thread_local std::string names;
        auto* h = static_cast<PoolHandle*>(p_pool);
        auto& env = static_cast<ScenarioEnvironment&>(h->pool->environment(0));
        robotik::RobotTeam& team = env.simulation().mission().team();
        robotik::JointSet const& joints =
            h->spec.robot.empty() ? team.robot().getJoints() : team.requireRobot(h->spec.robot).getJoints();
        names.clear();
        for (robotik::JointId i = 0; i < joints.countJoints(); ++i)
        {
            names += joints.getName(i) + "\n";
        }
        return names.c_str();
    });
}
