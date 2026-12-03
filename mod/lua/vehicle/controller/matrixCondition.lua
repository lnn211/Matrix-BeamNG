-- Hyundai Matrix (FC) para BeamNG.drive 0.40 - controlador de estado / desgaste
-- Licencia: MIT (ver LICENSE del repositorio)
--
-- El estado de cada componente al aparecer ya lo aplica JBeam (muelles, amortiguadores,
-- silentblocks, curva de par, embrague, turbo, radiador, frenos...). Este controlador
-- anade lo que JBeam no puede hacer por si solo:
--   * cuentakilometros total (km del coche + km recorridos) publicado en electrics
--   * desgaste progresivo mientras se conduce (embrague por energia de patinamiento,
--     frenos por energia de frenado, motor por regimen/carga/temperatura, etc.)
--   * nivel y consumo de aceite segun el estado del motor (gripaje sin aceite)
--   * testigo de calentadores (diesel) y de averia, averias aleatorias opcionales
-- Todo el acceso a funciones internas del juego esta protegido (pcall / comprobaciones
-- de tipo) para que una API distinta en otra version no rompa el vehiculo.

local M = {}
M.type = "auxiliary"
M.relevantDevice = nil
M.defaultOrder = 1500

local min, max, abs, floor, random = math.min, math.max, math.abs, math.floor, math.random
local function clamp(x, a, b) return min(max(x, a), b) end
local function num(v, d) v = tonumber(v); if v == nil or v ~= v then return d end return v end

local COMPONENTS = {"engine", "turbo", "inject", "clutch", "gearbox", "cooling", "mounts", "shock_F", "shock_R",
                    "spring", "bushing", "steering", "brakes", "exhaust", "battery"}
local NAMES = {
  engine = "motor", turbo = "turbo", inject = "inyectores", clutch = "embrague", gearbox = "caja de cambios",
  cooling = "refrigeracion", mounts = "soportes de motor", shock_F = "amortiguadores del.", shock_R = "amortiguadores tras.",
  spring = "muelles", bushing = "silentblocks", steering = "direccion", brakes = "frenos", exhaust = "escape", battery = "bateria"
}

local cfg = {}
local h0, h = {}, {}
local engine, clutchDev, gearbox
local clutchTorqueFields = {}
local appliedScale = 1
local faults = {}
local state = {
  km = 0, tripKm = 0, lastSpeed = 0, oil = 5, oilCap = 5, glowTimer = 0, lastIgnition = 0,
  failureTimer = 0, applyTimer = 0, publishTimer = 0, warnedOil = false, seized = false,
}

local function say(text, ttl)
  if guihooks and type(guihooks.message) == "function" then
    pcall(guihooks.message, "Hyundai Matrix: " .. text, ttl or 8, "matrixCondition")
  end
  if type(log) == "function" then log("I", "matrixCondition", text) end
end

-- ---------------------------------------------------------------------------- dispositivos
local function findDevices()
  engine, clutchDev, gearbox = nil, nil, nil
  if powertrain and type(powertrain.getDevice) == "function" then
    engine = powertrain.getDevice("mainEngine")
    clutchDev = powertrain.getDevice("clutch")
    gearbox = powertrain.getDevice("gearbox")
  end
  clutchTorqueFields = {}
  if type(clutchDev) == "table" then
    for k, v in pairs(clutchDev) do
      if type(v) == "number" and type(k) == "string" then
        local lk = k:lower()
        if lk:find("locktorque") or lk:find("maxclutchtorque") or lk:find("clutchtorque") then
          clutchTorqueFields[k] = v
        end
      end
    end
  end
end

local function setEngineScale(target)
  -- escala relativa de par a la salida del motor (compresion perdida, turbo roto, sin aceite)
  if type(engine) ~= "table" then return end
  target = clamp(target, 0, 1.2)
  if abs(target - appliedScale) < 0.005 then return end
  local rel = target / max(appliedScale, 1e-3)
  if type(engine.scaleOutputTorque) == "function" then
    local ok = pcall(engine.scaleOutputTorque, engine, rel, 0)
    if ok then appliedScale = target return end
  end
  if type(engine.outputTorqueState) == "number" then
    engine.outputTorqueState = clamp(engine.outputTorqueState * rel, 0, 1.2)
    appliedScale = target
  end
end

local function applyClutch()
  for k, base in pairs(clutchTorqueFields) do
    -- solo se reduce la capacidad si el embrague ya se ha desgastado durante la sesion
    local rel = (0.55 + 0.45 * h.clutch) / (0.55 + 0.45 * h0.clutch)
    clutchDev[k] = base * clamp(rel, 0.3, 1)
  end
end

-- ---------------------------------------------------------------------------- inicio
local function readConfig(jbeamData)
  cfg.km = num(jbeamData.km, 0)
  cfg.age = num(jbeamData.age, 0)
  cfg.maint = num(jbeamData.maint, 85) / 100
  cfg.climate = num(jbeamData.climate, 30) / 100
  cfg.city = num(jbeamData.city, 50) / 100
  cfg.failures = num(jbeamData.failures, 1) > 0.5
  cfg.progressive = num(jbeamData.progressive, 1) > 0.5
  cfg.wearRate = max(0, num(jbeamData.wearRate, 1))
  cfg.rust = num(jbeamData.rust, 0)
  cfg.oilCap = num(jbeamData.oilCapacity, 5)
  cfg.diesel = jbeamData.fuel == "diesel" or jbeamData.diesel == true
  for _, c in ipairs(COMPONENTS) do
    h0[c] = clamp(num(jbeamData["h_" .. c], 1), 0.02, 1)
    h[c] = h0[c]
  end
end

local function initState()
  state.km = cfg.km
  state.tripKm = 0
  state.oilCap = cfg.oilCap
  -- nivel de aceite inicial: un coche mal mantenido llega con el nivel bajo
  local m = cfg.maint
  state.oil = cfg.oilCap * clamp(0.62 + 0.38 * m / 0.6, 0.62, 1)
  state.seized = false
  faults = {}
  appliedScale = 1
end

local function init(jbeamData)
  readConfig(jbeamData or {})
  initState()
  findDevices()
  if v and v.data and v.data.mainEngine then
    local me = v.data.mainEngine
    if type(me.oilVolume) == "number" then state.oilCap = me.oilVolume end
    cfg.diesel = cfg.diesel or me.requiredEnergyType == "diesel"
  end
  if state.oil > state.oilCap then state.oil = state.oilCap end
  local worst, worstName = 1, nil
  for _, c in ipairs(COMPONENTS) do
    if h[c] < worst then worst, worstName = h[c], c end
  end
  if cfg.km > 0 then
    local txt = string.format("%d km, %.1f anos. Peor componente: %s (%d %%).", floor(cfg.km), cfg.age,
      NAMES[worstName] or "-", floor(worst * 100 + 0.5))
    say(txt, 10)
  end
end

local function initSecondStage()
  findDevices()
  applyClutch()
end

local function reset()
  -- la reparacion (tecla R) arregla los danos de choque, pero el desgaste se conserva
  findDevices()
  appliedScale = 1
  applyClutch()
end

-- ---------------------------------------------------------------------------- desgaste
local function wear(c, amount)
  if amount <= 0 then return end
  h[c] = clamp(h[c] - amount, 0.02, 1)
end

local function addFault(id, text, torqueFactor)
  if faults[id] then return end
  faults[id] = {text = text, torque = torqueFactor or 1}
  say("AVERIA - " .. text, 12)
end

local function engineScaleTarget()
  local s = (0.84 + 0.16 * h.engine) / (0.84 + 0.16 * h0.engine)
  if cfg.diesel then
    s = s * (0.94 + 0.06 * h.inject) / (0.94 + 0.06 * h0.inject)
  end
  for _, f in pairs(faults) do s = s * (f.torque or 1) end
  local oilFrac = state.oil / max(state.oilCap, 0.1)
  if oilFrac < 0.25 then s = s * (0.6 + 1.6 * oilFrac) end
  if state.seized then s = 0 end
  return s
end

local function progressiveWear(dt, ev)
  local speed = abs(num(ev.wheelspeed, 0))
  local dkm = speed * dt / 1000
  state.km = state.km + dkm
  state.tripKm = state.tripKm + dkm
  if not cfg.progressive or cfg.wearRate <= 0 then return end
  local k = cfg.wearRate
  local mEff = 1.35 - 0.7 * cfg.maint
  local rpm = num(ev.rpm, 0)
  local maxRpm = (engine and num(engine.maxRPM, 0)) or 0
  if maxRpm <= 0 then maxRpm = cfg.diesel and 4750 or 6300 end
  local throttle = num(ev.throttle, 0)
  local temp = num(ev.watertemp, 90)
  -- motor: esfuerzo segun regimen, carga y temperatura (frio + carga = mucho desgaste)
  local stress = 1 + 2.5 * clamp((rpm / maxRpm - 0.85) / 0.15, 0, 1) + 1.5 * throttle * clamp((60 - temp) / 40, 0, 1)
  local oilFrac = state.oil / max(state.oilCap, 0.1)
  if oilFrac < 0.4 then stress = stress * (1 + 8 * (0.4 - oilFrac)) end
  if temp > 115 then stress = stress * (1 + (temp - 115) * 0.3) end
  wear("engine", dkm * mEff / 420000 * stress * k)
  if cfg.diesel then
    wear("turbo", dkm * mEff * (0.8 + 0.4 * cfg.city) / 280000 * (1 + throttle) * k)
    wear("inject", dkm * mEff / 260000 * k)
  end
  wear("gearbox", dkm * mEff / 360000 * k)
  wear("shock_F", dkm / 160000 * k)
  wear("shock_R", dkm / 160000 * k)
  wear("bushing", dkm / 260000 * k)
  wear("spring", dkm / 520000 * k)
  wear("steering", dkm * mEff / 320000 * k)
  wear("cooling", dkm * mEff / 320000 * k)
  wear("mounts", dkm / 320000 * k)
  -- embrague: energia disipada por patinamiento (vida util ~1,2 GJ)
  if type(clutchDev) == "table" then
    local inAV = num(clutchDev.inputAV, nil)
    local outAV = num(clutchDev.outputAV1, nil)
    local tq = abs(num(clutchDev.outputTorque1, 0))
    if inAV and outAV then
      local slipPower = abs(inAV - outAV) * tq
      wear("clutch", slipPower * dt / 1.2e9 * k)
    end
  end
  -- frenos: energia cinetica disipada (vida de pastillas ~6 GJ)
  local brake = num(ev.brake, 0)
  if brake > 0.02 and speed < state.lastSpeed then
    local mass = 1400
    local dv = state.lastSpeed - speed
    local energy = mass * dv * (speed + dv * 0.5)
    wear("brakes", energy / 6e9 * k)
  end
  state.lastSpeed = speed
  -- aceite: consumo segun estado del motor (nuevo 0,05 L/1000 km; destrozado ~0,9 L/1000 km)
  local oilRate = 0.00005 + 0.00085 * (1 - h.engine) ^ 2
  state.oil = max(0, state.oil - dkm * oilRate * (1 + 0.6 * throttle) * k)
end

local function randomFailures(dt, ev)
  if not cfg.failures then return end
  state.failureTimer = state.failureTimer + dt
  if state.failureTimer < 30 then return end
  local hours = state.failureTimer / 3600
  state.failureTimer = 0
  if num(ev.wheelspeed, 0) < 3 then return end
  local load = num(ev.throttle, 0)
  local function roll(p) return random() < p end
  if cfg.diesel and roll(((1 - h.turbo) ^ 4) * 0.35 * hours * (0.5 + load)) then
    addFault("turbo", "turbo averiado (sin presion de soplado, humo azul)", 0.55)
  end
  if cfg.diesel and roll(((1 - h.inject) ^ 4) * 0.25 * hours) then
    addFault("injector", "inyector atascado (tirones y humo negro)", 0.82)
  end
  if roll(((1 - h.cooling) ^ 4) * 0.2 * hours) then
    addFault("coolant", "fuga de refrigerante: vigila la temperatura", 1)
  end
  if roll(((1 - h.gearbox) ^ 5) * 0.1 * hours) then
    addFault("synchro", "sincronizador de 2a gastado: rascara al cambiar rapido", 1)
  end
  if h.clutch < 0.12 then
    addFault("clutch", "embrague patinando: pierde par en marchas largas", 0.85)
  end
end

local function oilAndLights(dt, ev)
  local oilFrac = state.oil / max(state.oilCap, 0.1)
  electrics.values.matrix_oilwarn = oilFrac < 0.55 and 1 or 0
  if oilFrac < 0.55 and not state.warnedOil then
    state.warnedOil = true
    say(string.format("nivel de aceite bajo (%.1f L de %.1f L)", state.oil, state.oilCap), 10)
  end
  if oilFrac <= 0.06 and cfg.failures and not state.seized and num(ev.rpm, 0) > 500 then
    state.seized = true
    say("motor GRIPADO por falta de aceite", 15)
    if type(engine) == "table" and type(engine.lockUp) == "function" then pcall(engine.lockUp, engine) end
  end
  -- testigo de calentadores (diesel): al dar contacto con el motor frio
  local ign = num(ev.ignitionLevel, 0)
  if cfg.diesel and ign >= 2 and state.lastIgnition < 2 then
    local temp = num(ev.watertemp, 20)
    state.glowTimer = temp < 60 and (1.5 + 4 * (1 - h.battery)) or 0.3
  end
  state.lastIgnition = ign
  state.glowTimer = max(0, state.glowTimer - dt)
  electrics.values.matrix_glowplug = state.glowTimer > 0 and 1 or 0
  local cel = 0
  for _ in pairs(faults) do cel = 1 end
  if h.engine < 0.15 or (cfg.diesel and h.turbo < 0.1) then cel = 1 end
  electrics.values.matrix_cel = cel
end

local function publish()
  local ev = electrics.values
  ev.matrix_km = state.km
  ev.matrix_tripkm = state.tripKm
  ev.matrix_age = cfg.age
  ev.matrix_oil = state.oil
  ev.matrix_oilcap = state.oilCap
  ev.matrix_rust = cfg.rust
  for _, c in ipairs(COMPONENTS) do ev["matrix_h_" .. c] = h[c] end
  local n, txt = 0, ""
  for _, f in pairs(faults) do n = n + 1; txt = txt .. (n > 1 and " | " or "") .. f.text end
  ev.matrix_faults = n
  ev.matrix_faulttext = txt
end

local function updateGFX(dt)
  if not electrics or not electrics.values then return end
  local ev = electrics.values
  progressiveWear(dt, ev)
  randomFailures(dt, ev)
  oilAndLights(dt, ev)
  state.applyTimer = state.applyTimer + dt
  if state.applyTimer > 0.5 then
    state.applyTimer = 0
    setEngineScale(engineScaleTarget())
    applyClutch()
  end
  state.publishTimer = state.publishTimer + dt
  if state.publishTimer > 0.2 then
    state.publishTimer = 0
    publish()
  end
end

-- API publica (consola: controller.getControllerSafe("matrixCondition").getState())
local function getState()
  return {km = state.km, oil = state.oil, health = h, faults = faults}
end

local function addOil(liters)
  state.oil = clamp(state.oil + num(liters, state.oilCap), 0, state.oilCap)
  state.warnedOil = false
  say(string.format("aceite rellenado: %.1f L", state.oil), 5)
end

local function repairAll()
  for _, c in ipairs(COMPONENTS) do h[c] = 1 end
  faults = {}
  state.oil = state.oilCap
  state.seized = false
  say("todos los componentes reparados / sustituidos", 6)
end

M.init = init
M.initSecondStage = initSecondStage
M.reset = reset
M.updateGFX = updateGFX
M.getState = getState
M.addOil = addOil
M.repairAll = repairAll

return M
