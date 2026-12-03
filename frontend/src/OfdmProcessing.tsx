export type Processing = {
  window: 'rect' | 'hann' | 'hamming';
  cfar_mode: 'ca' | 'os' | 'go' | 'so';
  modulation: 'bpsk' | 'qpsk' | '16qam';
  receiver_mode: 'zf' | 'mf';
  interpolate: boolean;
  cfar_enabled?: boolean;
};

export const defaultProcessing: Processing = {
  window: 'rect', cfar_mode: 'ca', modulation: 'bpsk', receiver_mode: 'zf', interpolate: false,
};

export const modulationLabels = { bpsk: 'BPSK', qpsk: 'QPSK', '16qam': '16-QAM' };

export function OfdmProcessing({ settings, update, optionalCfar = false }: {
  settings: Processing;
  update: (settings: Processing) => void;
  optionalCfar?: boolean;
}) {
  return <details className="ofdm-processing">
    <summary>Signal processing</summary>
    <div>
      <label>Window function<select value={settings.window}
        onChange={(event) => update({ ...settings, window: event.target.value as Processing['window'] })}>
        <option value="rect">Rectangular</option><option value="hann">Hann</option><option value="hamming">Hamming</option>
      </select></label>
      <label>CFAR mode<select value={optionalCfar && !settings.cfar_enabled ? 'peak' : settings.cfar_mode}
        onChange={(event) => {
          const selected = event.target.value;
          update({ ...settings, cfar_mode: selected === 'peak' ? 'ca' : selected as Processing['cfar_mode'],
            ...(optionalCfar ? { cfar_enabled: selected !== 'peak' } : {}) });
        }}>
        {optionalCfar && <option value="peak">Peak only</option>}
        <option value="ca">CA-CFAR</option><option value="os">OS-CFAR</option>
        <option value="go">GO-CFAR</option><option value="so">SO-CFAR</option>
      </select></label>
      <label>Modulation<select value={settings.modulation}
        onChange={(event) => update({ ...settings, modulation: event.target.value as Processing['modulation'] })}>
        {Object.entries(modulationLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <label>Sensing receiver<select value={settings.receiver_mode}
        onChange={(event) => update({ ...settings, receiver_mode: event.target.value as Processing['receiver_mode'] })}>
        <option value="zf">Zero forcing (ZF)</option><option value="mf">Matched filter (MF)</option>
      </select></label>
      <label className="ofdm-checkbox"><input type="checkbox" checked={settings.interpolate}
        onChange={(event) => update({ ...settings, interpolate: event.target.checked })} /> Sub-bin interpolation</label>
    </div>
  </details>;
}
