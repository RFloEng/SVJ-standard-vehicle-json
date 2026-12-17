-- A small tyre model that the Magic Formula does not cover: saturating curves in slip ratio and slip angle, a pneumatic
-- trail that shrinks with slip, and a first-order lag of the lateral force (relaxation length, so the force builds up
-- over a distance and not at once). Tyre axes of spec 11.13 (ISO 8855): a positive slip angle gives a positive Fy.
-- Called as forces(inputs, dt, state); `state` carries the lagged force between calls.

local MU_X, MU_Y = 1.05, 1.0            -- peak friction coefficients
local CX, CY = 1.6, 1.4                 -- shape factors
local BX, BY = 12.0, 9.0                -- slope factors (per unit slip ratio, per rad)
local RELAX = 0.35                      -- relaxation length, m
local TRAIL = 0.035                     -- pneumatic trail at zero slip, m

function forces(inputs, dt, state)
  local Fz = inputs.Fz
  if Fz <= 0 then return { Fx = 0, Fy = 0, Mz = 0, My = 0 } end
  local mu = inputs.mu or 1
  local fx = mu * MU_X * Fz * math.sin(CX * math.atan(BX * inputs.kappa))
  local fy = mu * MU_Y * Fz * math.sin(CY * math.atan(BY * inputs.alpha))
  local gain = math.min(1, math.max(inputs.Vx, 0.5) * dt / RELAX)
  state.fy = (state.fy or fy) + (fy - (state.fy or fy)) * gain
  local trail = TRAIL / (1 + 8 * math.abs(inputs.alpha))
  return { Fx = fx, Fy = state.fy, Mz = -trail * state.fy, My = 0 }
end
