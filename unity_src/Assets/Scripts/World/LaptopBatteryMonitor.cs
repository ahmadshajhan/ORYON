#nullable enable
using System;
using Oryon.Core;
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Reads real Windows laptop battery level & charging state via SystemInfo.
    /// Proactively warns the player (HUD toast, chime, and optional voice bridge) at 30%, 20%, and 10%,
    /// and notifies when the charger is connected or disconnected.
    /// </summary>
    public class LaptopBatteryMonitor : MonoBehaviour
    {
        public event Action<string>? OnBatteryAlert;

        public OryonBackendBridge? Bridge;
        public float PollInterval = 4.0f;

        public float BatteryFraction { get; private set; } = -1f; // -1 = unknown/desktop
        public int BatteryPercent => BatteryFraction >= 0f ? Mathf.RoundToInt(BatteryFraction * 100f) : -1;
        public BatteryStatus Status { get; private set; } = BatteryStatus.Unknown;
        public bool IsCharging => Status == BatteryStatus.Charging || Status == BatteryStatus.Full;
        public bool IsLow => BatteryPercent >= 0 && BatteryPercent <= 25 && !IsCharging;
        public string DisplayText
        {
            get
            {
                if (BatteryPercent < 0) return "AC Power";
                string icon = IsCharging ? "CHG" : (IsLow ? "LOW" : "BAT");
                return $"{icon} {BatteryPercent}%";
            }
        }

        private float _timer;
        private int _lastThresholdWarned = 100;
        private BatteryStatus _lastStatus = BatteryStatus.Unknown;
        private bool _initialized;

        private void Start()
        {
            PollBattery(isFirst: true);
        }

        private void Update()
        {
            _timer += Time.deltaTime;
            if (_timer >= PollInterval)
            {
                _timer = 0f;
                PollBattery(isFirst: false);
            }
        }

        public void PollBattery(bool isFirst = false)
        {
            BatteryFraction = SystemInfo.batteryLevel;
            Status = SystemInfo.batteryStatus;
            EvaluateAlerts(BatteryPercent, Status, isFirst);
        }

        /// <summary>Pure test-friendly evaluator for low-battery thresholds & charger events.</summary>
        public string? EvaluateAlerts(int pct, BatteryStatus st, bool silentInit = false)
        {
            BatteryFraction = pct >= 0 ? Mathf.Clamp01(pct / 100f) : -1f;
            Status = st;
            string? msg = null;

            if (silentInit || !_initialized)
            {
                _initialized = true;
                _lastStatus = st;
                if (pct >= 0 && pct <= 20 && st == BatteryStatus.Discharging)
                {
                    _lastThresholdWarned = pct <= 10 ? 10 : 20;
                    msg = $"Battery is low ({pct}%)! Plug in your charger soon, Ahmad.";
                }
            }
            else
            {
                if (_lastStatus != st && pct >= 0)
                {
                    if (st == BatteryStatus.Charging && _lastStatus == BatteryStatus.Discharging)
                    {
                        _lastThresholdWarned = 100;
                        msg = $"Charger connected ({pct}%). Charging smoothly!";
                    }
                    else if (st == BatteryStatus.Discharging && _lastStatus == BatteryStatus.Charging)
                    {
                        msg = $"Unplugged — running on battery ({pct}%).";
                    }
                }
                _lastStatus = st;

                if (st == BatteryStatus.Discharging && pct >= 0)
                {
                    if (pct <= 10 && _lastThresholdWarned > 10)
                    {
                        _lastThresholdWarned = 10;
                        msg = msg != null && msg.StartsWith("Unplugged")
                            ? $"Unplugged — critical battery ({pct}%)! Connect your charger right now, Ahmad!"
                            : $"Critical battery ({pct}%)! Connect your charger right now, Ahmad!";
                    }
                    else if (pct <= 20 && _lastThresholdWarned > 20)
                    {
                        _lastThresholdWarned = 20;
                        msg = msg != null && msg.StartsWith("Unplugged")
                            ? $"Unplugged — battery low ({pct}%)! Please plug in your charger soon."
                            : $"Battery low ({pct}%)! Please plug in your charger soon.";
                    }
                    else if (pct <= 30 && _lastThresholdWarned > 30)
                    {
                        _lastThresholdWarned = 30;
                        msg = msg != null && msg.StartsWith("Unplugged")
                            ? $"Unplugged — battery down to {pct}%. Power saving reminder!"
                            : $"Battery down to {pct}%. Power saving reminder!";
                    }
                }
            }

            if (!string.IsNullOrEmpty(msg))
            {
                NatureAudioEngine.Current?.PlayBatteryAlert();
                OnBatteryAlert?.Invoke(msg);
            }
            return msg;
        }
    }
}
