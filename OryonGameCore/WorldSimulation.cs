using System;
using System.Collections.Generic;
using System.Numerics;

namespace OryonGameCore;

public enum AnimationState
{
    Idle,
    Walk,
    Run,
    Jump,
    Wave,
    Talk,
    FlySpace,
    Sit,
    Interact
}

public sealed record WorldObstacle(string Id, Vector3 Center, float Radius, float Height);

public sealed record WorldLocation(string Id, string Label, Vector3 Position, string AppCommand);

public sealed class AnimationController
{
    public AnimationState Current { get; private set; } = AnimationState.Idle;
    public AnimationState Previous { get; private set; } = AnimationState.Idle;
    public float BlendAlpha { get; private set; } = 1.0f;
    public float JawOpen { get; private set; }
    public float BlendSpeed { get; set; } = 6.5f;

    public void TransitionTo(AnimationState next)
    {
        if (next == Current) return;
        Previous = Current;
        Current = next;
        BlendAlpha = 0.0f;
    }

    public void Update(float dt, bool isSpeaking, float audioLevel)
    {
        if (BlendAlpha < 1.0f)
            BlendAlpha = Math.Min(1.0f, BlendAlpha + dt * BlendSpeed);

        float targetJaw = isSpeaking ? Math.Clamp(0.15f + audioLevel * 0.85f, 0.0f, 1.0f) : 0.0f;
        JawOpen += (targetJaw - JawOpen) * Math.Min(1.0f, dt * 22.0f);
    }
}

public sealed class PhysicsCollision
{
    public float WorldHalfExtent { get; set; } = 76.0f;
    public float Gravity { get; set; } = 9.81f;
    public List<WorldObstacle> Obstacles { get; } = new();

    public Vector3 ResolveCollisions(Vector3 position, float characterRadius)
    {
        float x = Math.Clamp(position.X, -WorldHalfExtent, WorldHalfExtent);
        float z = Math.Clamp(position.Z, -WorldHalfExtent, WorldHalfExtent);
        float y = Math.Max(0.0f, position.Y);

        foreach (var obs in Obstacles)
        {
            float dx = x - obs.Center.X;
            float dz = z - obs.Center.Z;
            float dist = MathF.Sqrt(dx * dx + dz * dz);
            float minDist = obs.Radius + characterRadius;
            if (dist < minDist && dist > 1e-4f && y < obs.Height)
            {
                float push = minDist - dist;
                x += (dx / dist) * push;
                z += (dz / dist) * push;
            }
        }
        return new Vector3(x, y, z);
    }
}

public sealed class CharacterController
{
    public string Id { get; }
    public Vector3 Position { get; set; }
    public Vector3 Velocity { get; private set; }
    public float YawRadians { get; private set; }
    public float WalkSpeed { get; set; } = 2.8f;
    public float RunSpeed { get; set; } = 5.4f;
    public float Radius { get; set; } = 0.55f;
    public bool IsGrounded { get; private set; } = true;
    public AnimationController Animator { get; } = new();

    public CharacterController(string id, Vector3 startPosition)
    {
        Id = id;
        Position = startPosition;
    }

    public void MoveToward(Vector3 target, bool sprint, float dt, PhysicsCollision physics, bool flySpace = false)
    {
        if (flySpace)
        {
            var diff = target - Position;
            Position += diff * Math.Min(1.0f, dt * 3.5f);
            IsGrounded = false;
            Animator.TransitionTo(AnimationState.FlySpace);
            return;
        }

        Vector3 flatDelta = new(target.X - Position.X, 0.0f, target.Z - Position.Z);
        float dist = flatDelta.Length();
        if (dist > 0.12f)
        {
            float speed = sprint ? RunSpeed : WalkSpeed;
            Vector3 dir = Vector3.Normalize(flatDelta);
            Velocity = dir * speed;
            Vector3 next = Position + Velocity * dt;
            next.Y = target.Y;
            Position = physics.ResolveCollisions(next, Radius);
            float targetYaw = MathF.Atan2(dir.X, dir.Z);
            float dYaw = WrapAngle(targetYaw - YawRadians);
            YawRadians += dYaw * Math.Min(1.0f, dt * 10.0f);
            IsGrounded = Position.Y <= 0.05f;
            Animator.TransitionTo(sprint ? AnimationState.Run : AnimationState.Walk);
        }
        else
        {
            Velocity = Vector3.Zero;
            IsGrounded = true;
            if (Animator.Current is AnimationState.Walk or AnimationState.Run)
                Animator.TransitionTo(AnimationState.Idle);
        }
    }

    private static float WrapAngle(float a)
    {
        while (a > MathF.PI) a -= 2.0f * MathF.PI;
        while (a < -MathF.PI) a += 2.0f * MathF.PI;
        return a;
    }
}

public sealed class RLNavigationAgent
{
    public float CumulativeReward { get; private set; }
    public int CompletedGoals { get; private set; }
    public float ExplorationEpsilon { get; set; } = 0.15f;
    private readonly Random _rng = new(42);
    private readonly List<WorldLocation> _locations;
    private int _currentIdx;

    public RLNavigationAgent(List<WorldLocation> locations) => _locations = locations;

    public WorldLocation ActiveGoal => _locations[_currentIdx % Math.Max(1, _locations.Count)];

    public Vector3 ComputeSteeringAction(Vector3 currentPos, Vector3 velocity, PhysicsCollision physics)
    {
        var goal = ActiveGoal.Position;
        Vector3 toGoal = goal - currentPos;
        float dist = MathF.Sqrt(toGoal.X * toGoal.X + toGoal.Z * toGoal.Z);
        if (dist < 1.15f)
        {
            CumulativeReward += 25.0f;
            CompletedGoals++;
            _currentIdx = _rng.NextDouble() < ExplorationEpsilon
                ? _rng.Next(_locations.Count)
                : (_currentIdx + 1) % _locations.Count;
            return currentPos;
        }

        // PD attraction + obstacle repulsion field
        Vector3 steer = Vector3.Normalize(new Vector3(toGoal.X, 0.0f, toGoal.Z)) - velocity * 0.08f;
        foreach (var obs in physics.Obstacles)
        {
            Vector3 away = new(currentPos.X - obs.Center.X, 0.0f, currentPos.Z - obs.Center.Z);
            float d = away.Length();
            float safe = obs.Radius + 1.8f;
            if (d < safe && d > 1e-4f)
            {
                steer += Vector3.Normalize(away) * ((safe - d) * 1.4f);
            }
        }
        CumulativeReward -= 0.005f * dist;
        return currentPos + Vector3.Normalize(steer) * 2.5f;
    }
}

public sealed class WorldManager
{
    public PhysicsCollision Physics { get; } = new();
    public CharacterController MainCharacter { get; }
    public CharacterController RobotAssistant { get; }
    public CharacterController RaccoonCompanion { get; }
    public List<WorldLocation> Locations { get; } = new();
    public RLNavigationAgent NavigationAgent { get; }

    public WorldManager()
    {
        Locations.AddRange(new[]
        {
            new WorldLocation("bar", "Steampunk Bar HQ", new Vector3(0, 0, -4), "open_bar"),
            new WorldLocation("city", "Fantastic City Plaza", new Vector3(0, 0, 8), "open_city"),
            new WorldLocation("youtube", "YouTube Pavilion", new Vector3(-11, 0, 2), "open youtube"),
            new WorldLocation("mail", "Mail Hub", new Vector3(11, 0, 2), "open gmail"),
            new WorldLocation("rocket", "Space Launchpad", new Vector3(16, 0, -10), "go space"),
            new WorldLocation("space", "Outer Space Orbit", new Vector3(0, 22, 0), "go space"),
        });

        Physics.Obstacles.AddRange(new[]
        {
            new WorldObstacle("steampunk_bar_core", new Vector3(0, 0, -12), 6.5f, 12.0f),
            new WorldObstacle("rocket_pad", new Vector3(16, 0, -10), 2.8f, 8.0f),
        });

        MainCharacter = new CharacterController("pixellabs_main", new Vector3(0, 0, 3.5f));
        RobotAssistant = new CharacterController("oryon_robot", new Vector3(2.1f, 0, 3.2f));
        RaccoonCompanion = new CharacterController("raccoon_pet", new Vector3(-1.9f, 0, 3.6f));
        NavigationAgent = new RLNavigationAgent(Locations);
    }

    public void Tick(float dt, bool rlEnabled, bool isSpeaking, float audioLevel, bool inSpace)
    {
        Vector3 mainTarget = rlEnabled
            ? NavigationAgent.ComputeSteeringAction(MainCharacter.Position, MainCharacter.Velocity, Physics)
            : MainCharacter.Position;
        MainCharacter.MoveToward(mainTarget, rlEnabled, dt, Physics, inSpace);
        MainCharacter.Animator.Update(dt, false, 0.0f);

        Vector3 robotTarget = MainCharacter.Position + new Vector3(1.8f, inSpace ? 0.6f : 0.0f, 0.4f);
        RobotAssistant.MoveToward(robotTarget, false, dt, Physics, inSpace);
        RobotAssistant.Animator.Update(dt, isSpeaking, audioLevel);

        Vector3 raccoonTarget = MainCharacter.Position + new Vector3(-1.6f, 0.0f, 0.6f);
        RaccoonCompanion.MoveToward(raccoonTarget, false, dt, Physics, false);
        RaccoonCompanion.Animator.Update(dt, false, 0.0f);
    }
}
