import { useEffect, useRef, useState } from 'react';
import { Activity, ArrowUpRight } from 'lucide-react';
import { predictRisk } from '../services/api.js';

const initialInputs = {
  precipitationMm: '', rainMm: '', temperatureMeanC: '', relativeHumidityMeanPct: '',
  riverDischargeM3s: '', soilMoisture0To100cmM3m3: '',
};
const riskNames = ['Low Risk', 'Medium Risk', 'High Risk'];
const inputLabels = {
  precipitationMm: 'Current precipitation', rainMm: 'Rainfall total',
  temperatureMeanC: 'Temperature mean', relativeHumidityMeanPct: 'Humidity mean',
  riverDischargeM3s: 'River discharge', soilMoisture0To100cmM3m3: 'Soil moisture',
};
const dischargeTestSamples = [
  { label: 'Lower sample', percentile: 'p10', value: 0.11 },
  { label: 'Median sample', percentile: 'median', value: 1.4 },
  { label: 'Upper sample', percentile: 'p90', value: 21.08 },
];

export default function FloodPrediction({ location, weather, rainfall, modelReady, onPrediction, dataVersion = 0 }) {
  const [inputs, setInputs] = useState(initialInputs);
  const [result, setResult] = useState(null);
  const [dischargeTestSample, setDischargeTestSample] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [autoStatus, setAutoStatus] = useState('');
  const hasSuccessfulPrediction = useRef(false);
  const requestInFlight = useRef(false);
  const lastDataVersion = useRef(dataVersion);

  useEffect(() => {
    setInputs(initialInputs);
    setResult(null);
    setError('');
    setDischargeTestSample(null);
    setAutoStatus('');
    hasSuccessfulPrediction.current = false;
    lastDataVersion.current = dataVersion;
  }, [location?.locationId]);

  const today = new Date().toISOString().slice(0, 10);
  const todayRainMm = rainfall?.forecast?.find((item) => item.date === today)?.rainMm;
  useEffect(() => {
    setInputs((current) => ({
      ...current,
      precipitationMm: rainfall?.currentPrecipitationMm ?? current.precipitationMm,
      rainMm: todayRainMm ?? current.rainMm,
      temperatureMeanC: weather?.temperatureMeanC ?? current.temperatureMeanC,
    }));
  }, [location?.locationId, rainfall?.currentPrecipitationMm, todayRainMm, weather?.temperatureMeanC]);

  function updateInput(event) {
    const { name, value } = event.target;
    setInputs((current) => ({ ...current, [name]: value }));
    if (name === 'riverDischargeM3s') setDischargeTestSample(null);
    setResult(null);
    setError('');
  }

  function useDischargeTestSample(sample) {
    setInputs((current) => ({ ...current, riverDischargeM3s: String(sample.value) }));
    setDischargeTestSample(sample);
    setResult(null);
    setError('');
  }

  function inputsWithLatestWeather(baseInputs) {
    return {
      ...baseInputs,
      precipitationMm: rainfall?.currentPrecipitationMm ?? baseInputs.precipitationMm,
      rainMm: todayRainMm ?? baseInputs.rainMm,
      temperatureMeanC: weather?.temperatureMeanC ?? baseInputs.temperatureMeanC,
    };
  }

  async function runPrediction(baseInputs, automatic = false) {
    if (requestInFlight.current) return;
    if (!location) {
      setError('Select a configured monitoring station before running a prediction.');
      return;
    }
    if (!modelReady) {
      setError('The FastAPI backend or one of its XGBoost models is unavailable. Start the backend and check its health before predicting.');
      return;
    }
    const currentInputs = inputsWithLatestWeather(baseInputs);
    const missing = Object.entries(currentInputs)
      .filter(([, value]) => value === '' || !Number.isFinite(Number(value)))
      .map(([name]) => inputLabels[name]);
    if (missing.length) {
      setError(`Enter valid measurements for: ${missing.join(', ')}.`);
      return;
    }
    const values = Object.fromEntries(Object.entries(currentInputs).map(([name, value]) => [name, Number(value)]));
    const invalid = [];
    if (values.precipitationMm < 0) invalid.push('Current precipitation must be 0 mm or greater');
    if (values.rainMm < 0) invalid.push('Rainfall total must be 0 mm or greater');
    if (values.temperatureMeanC < -60 || values.temperatureMeanC > 60) invalid.push('Temperature mean must be between -60 and 60 °C');
    if (values.relativeHumidityMeanPct < 0 || values.relativeHumidityMeanPct > 100) invalid.push('Humidity mean must be between 0 and 100%');
    if (values.riverDischargeM3s < 0) invalid.push('River discharge must be 0 m³/s or greater');
    if (values.soilMoisture0To100cmM3m3 < 0 || values.soilMoisture0To100cmM3m3 > 1) invalid.push('Soil moisture must be between 0 and 1 m³/m³');
    if (invalid.length) {
      setError(`${invalid.join('. ')}.`);
      return;
    }
    requestInFlight.current = true;
    setBusy(true);
    setError('');
    try {
      const now = new Date().toISOString();
      const prediction = await predictRisk({
        date: now,
        location: location.name,
        river: location.river,
        basin: location.basin,
        dhmStation: location.dhmStation,
        latitude: location.latitude,
        longitude: location.longitude,
        elevationM: location.elevationM,
        precipitationMm: Number(currentInputs.precipitationMm),
        rainMm: Number(currentInputs.rainMm),
        temperatureMeanC: Number(currentInputs.temperatureMeanC),
        relativeHumidityMeanPct: Number(currentInputs.relativeHumidityMeanPct),
        riverDischargeM3s: Number(currentInputs.riverDischargeM3s),
        soilMoisture0To100cmM3m3: Number(currentInputs.soilMoisture0To100cmM3m3),
        provenance: {
          dataSource: dischargeTestSample
            ? `Open-Meteo data and test-only ${dischargeTestSample.percentile} discharge sample from the bundled training data`
            : 'Open-Meteo observations and operator-supplied humidity, discharge, and soil moisture',
          dataType: 'mixed', isSimulated: Boolean(dischargeTestSample), retrievedAt: now,
        },
      });
      setResult(prediction);
      hasSuccessfulPrediction.current = true;
      onPrediction(prediction);
      setAutoStatus(automatic ? `Automatically recalculated at ${new Date().toLocaleTimeString()}` : 'Automatic recalculation is enabled after fresh model inputs change.');
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      requestInFlight.current = false;
      setBusy(false);
    }
  }

  useEffect(() => {
    if (dataVersion === lastDataVersion.current) return;
    lastDataVersion.current = dataVersion;
    if (hasSuccessfulPrediction.current) runPrediction(inputs, true);
  }, [dataVersion, inputs, weather, rainfall, location?.locationId]);

  function submit(event) {
    event.preventDefault();
    runPrediction(inputs);
  }

  const riskName = result ? riskNames[result.floodRiskLevel] : '';

  return <article className="panel analysis" id="analysis">
    <div className="data-panel-title"><div className="data-panel-icon"><Activity size={15} /></div><div><h3>XGBoost analysis</h3><p>Daily measurements; unknown inputs are never filled automatically.</p></div><span className="model-tag">{modelReady ? 'READY' : 'UNAVAILABLE'}</span></div>
    <form onSubmit={submit} noValidate>
      <div className="form-data-note"><b>Review source and measurement time.</b> Weather and rainfall update periodically. After the first successful prediction, the model recalculates when its fresh rainfall or temperature features change. Humidity mean, discharge, and soil moisture remain user supplied.</div>
      <div className="input-grid connected-inputs">
        <label>Current precipitation<span>mm · Open-Meteo</span><input name="precipitationMm" type="number" min="0" step="any" required value={inputs.precipitationMm} onChange={updateInput} /></label>
        <label>Rainfall total<span>mm · daily forecast</span><input name="rainMm" type="number" min="0" step="any" required value={inputs.rainMm} onChange={updateInput} /></label>
        <label>Temperature mean<span>°C · daily forecast</span><input name="temperatureMeanC" type="number" min="-60" max="60" step="any" required value={inputs.temperatureMeanC} onChange={updateInput} /></label>
        <label>Humidity mean<span>% · measured input</span><input name="relativeHumidityMeanPct" type="number" min="0" max="100" step="any" required value={inputs.relativeHumidityMeanPct} onChange={updateInput} /></label>
        <div className="discharge-input-group"><label>River discharge<span>m³/s · live gauge unavailable</span><input name="riverDischargeM3s" type="number" min="0" step="any" required value={inputs.riverDischargeM3s} onChange={updateInput} /></label>
          <div className="discharge-test-controls"><small>Test-only values from historical training data; not verified or current gauge readings.</small><div>{dischargeTestSamples.map((sample) => <button type="button" key={sample.percentile} onClick={() => useDischargeTestSample(sample)} aria-pressed={dischargeTestSample?.percentile === sample.percentile}>{sample.label} · {sample.value} m³/s</button>)}</div></div>
        </div>
        <label>Soil moisture (0–100 cm)<span>m³/m³ · measured input</span><input name="soilMoisture0To100cmM3m3" type="number" min="0" max="1" step="any" required value={inputs.soilMoisture0To100cmM3m3} onChange={updateInput} /></label>
      </div>
      {!modelReady && <p className="error" role="status">Connect to the FastAPI backend and load both XGBoost models before predicting.</p>}
      <button className="primary-button" type="submit" disabled={busy || !location || !modelReady} aria-describedby="prediction-button-help">{busy ? 'Calculating…' : 'Run XGBoost analysis'} <ArrowUpRight size={14} /></button>
      <small id="prediction-button-help" className="prediction-button-help">{!location ? 'Select a monitoring station first.' : !modelReady ? 'Prediction is unavailable until the backend and models are ready.' : 'Click to check required measurements and request a real model prediction.'}</small>
      {error && <p className="error" role="alert">{error}</p>}
      {autoStatus && <p className="auto-prediction-status" aria-live="polite">{autoStatus}</p>}
    </form>
    {result && <div className="prediction-result" role="status">
      <div className="result-head"><span>PREDICTION · PROVISIONAL LABELS</span><b>NOT AN ALERT</b></div>
      <div className="result-main"><div><strong className={`risk-result-badge risk-${result.floodRiskLevel}`}>{riskName}</strong><p>Flood outcome: <b>{result.floodOutcome === 1 ? 'Flood (1)' : 'No Flood (0)'}</b>. This is not a validated forecast.</p></div><b className="percent">{(result.floodProbability * 100).toFixed(1)}<small>%</small></b></div>
      <div className="prediction-meta"><span>Risk class: {result.floodRiskLevel}</span><span>{dischargeTestSample ? `Test discharge input: ${dischargeTestSample.value} m³/s (${dischargeTestSample.percentile})` : result.provenance?.dataSource}</span></div>
      {result.modelVersion && <div className="prediction-meta"><span>Model: {result.model} · {result.modelVersion}</span></div>}
      {result.consistencyWarning && <p className="error" role="alert">{result.consistencyWarning}</p>}
      {result.warning && <small>{result.warning}</small>}
      {result.riskProbabilities && <div className="prediction-meta"><span>Risk class probabilities: {riskNames.map((name, index) => `${name} ${(result.riskProbabilities[String(index)] * 100).toFixed(1)}%`).join(' · ')}</span></div>}
    </div>}
  </article>;
}
