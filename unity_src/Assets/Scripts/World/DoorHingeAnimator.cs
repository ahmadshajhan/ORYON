#nullable enable
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Smoothly swings a wooden building door open/closed on its hinge when Hero approaches or presses E.
    /// Must live in DoorHingeAnimator.cs for clean Unity serialization.
    /// </summary>
    public class DoorHingeAnimator : MonoBehaviour
    {
        public float OpenAngle = 92f;
        public float Speed = 5.5f;
        public bool IsOpen;

        private Quaternion _closedRot;
        private float _current;

        private void Awake()
        {
            _closedRot = transform.localRotation;
        }

        public void Open() => IsOpen = true;
        public void Close() => IsOpen = false;
        public void Toggle() => IsOpen = !IsOpen;

        private void Update()
        {
            float target = IsOpen ? OpenAngle : 0f;
            _current = Mathf.MoveTowards(_current, target, Speed * 28f * Time.deltaTime);
            transform.localRotation = _closedRot * Quaternion.Euler(0f, _current, 0f);
        }
    }
}
