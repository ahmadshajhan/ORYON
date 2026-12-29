#nullable enable
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Interactive doorway portal allowing Hero & Companions to enter/exit furnished building interiors (press E).
    /// Must live in BuildingDoorPortal.cs for clean Unity serialization.
    /// </summary>
    public class BuildingDoorPortal : MonoBehaviour
    {
        public string Label = "Home Cottage";
        public string PromptAction = "enter";
        public Vector3 DestinationPosition;
        public float DestinationYaw;
        public float InteractRadius = 3.2f;
        public bool IsExitDoor;
        public DoorHingeAnimator? DoorHinge;
    }
}
