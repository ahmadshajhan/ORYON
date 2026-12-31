#nullable enable
using System;
using UnityEngine;

namespace Oryon.AI
{
    public enum CharacterLocomotionState { Idle, Walk, Run, Talk, Wave, Work, Sit }

    /// <summary>
    /// Smooth transition animation driver supporting BOTH Mecanim AnimatorController
    /// (damped Speed float + smooth state crossfades) and Legacy Animation fallback.
    /// Eliminates snap/pop cuts between Idle, Walk, Run, Talk, Wave, and Work.
    /// </summary>
    public class OryonCharacterAnimator : MonoBehaviour
    {
        public float WalkNaturalSpeed = 1.35f;
        public float RunNaturalSpeed = 3.20f;
        public float SpeedDampTime = 0.14f;
        public float TransitionSeconds = 0.22f;

        public CharacterLocomotionState CurrentState { get; private set; } = CharacterLocomotionState.Idle;
        public float SmoothedSpeed { get; private set; }
        public string ActiveClipName { get; private set; } = "";
        public bool UsesMecanim => _animator != null && _animator.runtimeAnimatorController != null;

        private Animator? _animator;
        private Animation? _legacy;
        private float _gestureTimer;

        private static readonly int HashSpeed = Animator.StringToHash("Speed");
        private static readonly int HashTalking = Animator.StringToHash("IsTalking");
        private static readonly int HashWave = Animator.StringToHash("Wave");
        private static readonly int HashWork = Animator.StringToHash("Work");

        private void Awake()
        {
            _animator = GetComponentInChildren<Animator>();
            _legacy = GetComponentInChildren<Animation>();
            if (_legacy != null) _legacy.enabled = true;
            PlayState(CharacterLocomotionState.Idle, 0f, immediate: true);
        }

        public void SetMotion(float horizontalSpeed, bool isTalking)
        {
            float dt = Mathf.Max(0.001f, Time.deltaTime);
            SmoothedSpeed = Mathf.MoveTowards(SmoothedSpeed, horizontalSpeed, dt * 6.0f);
            if (_gestureTimer > 0f)
            {
                _gestureTimer -= dt;
                return;
            }
            if (isTalking && SmoothedSpeed < 0.2f)
                PlayState(CharacterLocomotionState.Talk, SmoothedSpeed);
            else if (SmoothedSpeed >= RunNaturalSpeed * 0.72f)
                PlayState(CharacterLocomotionState.Run, SmoothedSpeed);
            else if (SmoothedSpeed >= 0.12f)
                PlayState(CharacterLocomotionState.Walk, SmoothedSpeed);
            else
                PlayState(CharacterLocomotionState.Idle, 0f);
        }

        public void TriggerGesture(CharacterLocomotionState gesture, float durationSec = 2.0f)
        {
            _gestureTimer = Mathf.Max(0.2f, durationSec);
            PlayState(gesture, 0f);
        }

        public void PlayState(CharacterLocomotionState state, float speed, bool immediate = false)
        {
            CurrentState = state;
            if (UsesMecanim && _animator != null)
            {
                _animator.SetFloat(HashSpeed, speed, immediate ? 0f : SpeedDampTime, Time.deltaTime);
                _animator.SetBool(HashTalking, state == CharacterLocomotionState.Talk);
                if (state == CharacterLocomotionState.Wave) _animator.SetTrigger(HashWave);
                if (state == CharacterLocomotionState.Work) _animator.SetTrigger(HashWork);
                ActiveClipName = state.ToString();
                return;
            }

            if (_legacy == null) return;
            string[] keywords = state switch
            {
                CharacterLocomotionState.Run => new[] { "run", "running" },
                CharacterLocomotionState.Walk => new[] { "walk", "walking" },
                CharacterLocomotionState.Talk => new[] { "talk", "idle", "standing" },
                CharacterLocomotionState.Wave => new[] { "hello", "wave", "clapping", "yes", "idle" },
                CharacterLocomotionState.Work => new[] { "clapping", "pickup", "talk", "idle" },
                CharacterLocomotionState.Sit => new[] { "sitting", "sit", "idle" },
                _ => new[] { "idle", "standing" },
            };
            bool loop = state != CharacterLocomotionState.Wave;
            string? clip = CompanionFollower.FindClip(_legacy, keywords);
            if (string.IsNullOrEmpty(clip)) return;
            var st = _legacy[clip];
            if (st == null) return;

            float targetRate = state switch
            {
                CharacterLocomotionState.Run => Mathf.Clamp(speed / Mathf.Max(0.4f, RunNaturalSpeed), 0.85f, 1.35f),
                CharacterLocomotionState.Walk => Mathf.Clamp(speed / Mathf.Max(0.4f, WalkNaturalSpeed), 0.75f, 1.40f),
                _ => 1.0f,
            };
            st.wrapMode = loop ? WrapMode.Loop : WrapMode.Once;
            st.speed = Mathf.Lerp(st.speed, targetRate, 0.25f);
            st.weight = 1f;
            if (clip == ActiveClipName && _legacy.IsPlaying(clip)) return;

            _legacy.enabled = true;
            if (immediate || string.IsNullOrEmpty(ActiveClipName))
                _legacy.Play(clip);
            else
                _legacy.CrossFade(clip, TransitionSeconds);
            ActiveClipName = clip;
        }
    }
}
