import { FolderOpen } from 'lucide-react';
import { useRef, useState, type ChangeEvent } from 'react';
import { type ExperimentResult } from './experiment';
import { ExperimentResults } from './ExperimentResults';
import { validExperimentResult } from './offlineExperiment';
import { RoadJointReview, validRoadJointRecord, type RoadJointRecord } from './RoadJointReview';

export function OfflineExperiments() {
  const [record, setRecord] = useState<{ filename: string; result: ExperimentResult | RoadJointRecord } | null>(null);
  const [error, setError] = useState('');
  const request = useRef(0);
  const result = record?.result;

  async function openRecord(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    const current = ++request.current;
    setRecord(null);
    setError('');
    try {
      if (file.size > 1_048_576) throw new Error('Choose an experiment result smaller than 1 MiB.');
      const data: unknown = JSON.parse(await file.text());
      if (!validExperimentResult(data) && !validRoadJointRecord(data)) throw new Error('Incompatible or inconsistent experiment result (expected version 1).');
      if (current === request.current) setRecord({ filename: file.name, result: data });
    } catch (failure) {
      if (current === request.current) setError(failure instanceof SyntaxError ? 'This file is not valid JSON.'
        : failure instanceof Error ? failure.message : 'Unable to open the experiment result.');
    }
  }

  return <section className="panel propagation" aria-labelledby="offline-heading">
    <header className="panel-head">
      <h2 id="offline-heading"><FolderOpen /> Offline experiment review</h2>
      <span className="solver-status" data-ready={!!result} role="status" aria-label="Record status">
        {result ? 'Precomputed' : error ? 'Record rejected' : 'No record loaded'}
      </span>
    </header>
    <div className="traffic-body">
      <p className="model-note">Open a RadioTwin result JSON to review a previous run without the solver.</p>
      <div className="ray-actions experiment-controls">
        <label>Open result JSON<input type="file" accept=".json,application/json" onChange={openRecord} /></label>
      </div>
      {error && <p className="propagation-error" role="alert">{error}</p>}
      {record && <>
        {record.result.kind === 'research_road_joint' ? <>
          <p className="model-note record-name">{record.filename} · Scene <code>{record.result.scene_id}</code></p>
          <RoadJointReview key={record.result.id} result={record.result} />
        </> : <>
          <p className="model-note record-name">{record.filename} · Source mode <code>{record.result.mode}</code> · Scene <code>{record.result.configuration.scene}</code></p>
          <ExperimentResults result={record.result} />
        </>}
      </>}
    </div>
  </section>;
}
