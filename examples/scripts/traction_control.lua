-- Traction control: removes engine torque in proportion to the excess slip of the driven wheels.
-- Inputs (spec 32.3): wheel_slip_ratio per station, speed.  Output: engine_torque_cut (0..1).
-- The thresholds mirror driver_controls.traction_control, the declarative fallback.

local SLIP_START = 0.15     -- slip ratio at which the cut starts
local SLIP_FULL  = 0.35     -- slip ratio at which the cut is at its maximum
local CUT_MAX    = 0.8      -- largest fraction of torque removed
local MIN_SPEED  = 1.4      -- m/s: below this the aid stays off

function step(inputs, dt, state)
  if inputs.speed < MIN_SPEED then
    return { engine_torque_cut = 0 }
  end
  local worst = 0
  for _, s in pairs(inputs.wheel_slip_ratio) do
    if s > worst then worst = s end
  end
  local x = (worst - SLIP_START) / (SLIP_FULL - SLIP_START)
  if x < 0 then x = 0 elseif x > 1 then x = 1 end
  -- first-order smoothing of the cut, so that it does not chatter
  local target = CUT_MAX * x
  local cut = (state.cut or 0) + (target - (state.cut or 0)) * math.min(1, dt / 0.05)
  state.cut = cut
  return { engine_torque_cut = cut }
end
