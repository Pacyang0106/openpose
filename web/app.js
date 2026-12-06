import { prepareSand, changeSand } from './sand.js';

const get = id => document.getElementById(id);
prepareSand([[1, 2], [2, 3], [3, 4], [2, 5], [4, 5]]);
const skeleton = get('skeleton');
const context = skeleton.getContext('2d');
const bones = [[1,2],[2,3],[3,4],[1,5],[5,6],[6,7],[1,8],[8,9],[9,10],[10,11],[8,12],[12,13],[13,14],[1,0]];
const colors = ['#f3c787','#87d8bc','#92bced','#dba1d0'];
let audio, oscillator, gain;
let enabled = false;
let latest = null;
let receivedAt = 0;
let selected = null;
let token;
let lastFrameFetch = 0;
let pendingFrame = false;
let initialized = false;

function mute() {
  if (audio) gain.gain.setTargetAtTime(0, audio.currentTime, .04);
  get('frequency').textContent = '—';
  get('output').textContent = enabled ? '等待有效姿勢 · 靜音' : '聲音未啟用';
}

function updateAudio() {
  const valid = latest && !latest.stale && latest.frequency !== null
    && performance.now() - receivedAt < 700 && !document.hidden;
  if (!valid) {
    mute();
    return;
  }
  get('frequency').textContent = latest.frequency;
  if (audio) {
    oscillator.frequency.setValueAtTime(latest.frequency, audio.currentTime);
    gain.gain.setTargetAtTime(enabled ? Number(get('volume').value) / 100 : 0, audio.currentTime, .04);
  }
  get('output').textContent = enabled ? '正弦波 · 輸出中' : '聲音未啟用';
}

get('sound').onclick = async () => {
  try {
    if (!audio) {
      audio = new AudioContext();
      oscillator = audio.createOscillator();
      gain = audio.createGain();
      oscillator.type = 'sine';
      gain.gain.value = 0;
      oscillator.connect(gain).connect(audio.destination);
      oscillator.start();
    }
    await audio.resume();
    enabled = !enabled;
    get('sound').textContent = enabled ? '關閉聲音輸出' : '啟用聲音輸出';
    get('sound').setAttribute('aria-pressed', String(enabled));
    updateAudio();
  } catch {
    get('notice').textContent = '聲音啟動失敗，請檢查瀏覽器音訊設定。';
  }
};
get('volume').oninput = () => {
  get('volume-label').textContent = get('volume').value + '%';
  updateAudio();
};

async function post(path, payload) {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Session-Token': token },
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(4000),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || '操作失敗');
}

get('camera-reconnect').onclick = async () => {
  const button = get('camera-reconnect');
  button.disabled = true;
  try {
    await post('/api/camera/reconnect', {});
    get('notice').textContent = '正在連接鏡頭，請等待預覽影像出現。';
  } catch (error) {
    get('notice').textContent = error.message;
  } finally {
    button.disabled = false;
  }
};

function createControls(presets) {
  presets.forEach((preset, index) => {
    const row = document.createElement('div');
    row.className = 'preset';
    const name = document.createElement('span');
    name.textContent = `0${index + 1}  ${preset.name} · ${preset.people}人`;
    const hz = document.createElement('span');
    hz.className = 'hz';
    row.append(name, hz);
    get('presets').append(row);
    const field = document.createElement('label');
    field.className = 'field';
    field.append(preset.name);
    const input = document.createElement('input');
    Object.assign(input, { type: 'number', min: '20', max: '10000', step: '.01', required: true, value: preset.frequency });
    field.append(input, 'Hz');
    get('fields').append(field);
    const capture = document.createElement('button');
    capture.type = 'button';
    capture.textContent = `記錄姿勢 0${index + 1} · ${preset.name}`;
    capture.onclick = async () => {
      try {
        await post('/api/capture', { index });
        get('notice').textContent = '已記錄真人姿勢，請維持動作以確認比對結果。';
      } catch (error) {
        get('notice').textContent = error.message;
      }
    };
    get('captures').append(capture);
  });
}
get('frequencies').onsubmit = async event => {
  event.preventDefault();
  try {
    const frequencies = [...get('fields').querySelectorAll('input')].map(input => input.valueAsNumber);
    await post('/api/frequencies', { frequencies });
    get('notice').textContent = '五組頻率已儲存到 config.json。';
  } catch (error) {
    get('notice').textContent = error.message;
  }
};

function drawPeople(state) {
  skeleton.width = state.width || 640;
  skeleton.height = state.height || 480;
  context.clearRect(0, 0, skeleton.width, skeleton.height);
  state.people.forEach((person, index) => {
    context.strokeStyle = context.fillStyle = colors[index % colors.length];
    context.lineWidth = 3;
    for (const [a, b] of bones) {
      if (Math.min(person[a][2], person[b][2]) < .25) continue;
      context.beginPath();
      context.moveTo(person[a][0], person[a][1]);
      context.lineTo(person[b][0], person[b][1]);
      context.stroke();
    }
    for (const [x, y, confidence] of person) {
      if (confidence < .25) continue;
      context.beginPath();
      context.arc(x, y, 4, 0, 2 * Math.PI);
      context.fill();
    }
  });
}

function render(state) {
  token = state.token;
  get('camera-reconnect').hidden = state.mode !== 'native';
  if (!initialized) {
    createControls(state.presets);
    initialized = true;
  }
  get('mode').textContent = state.mode === 'demo'
    ? '示範模式 · 合成骨架會自動輪播，未使用攝影機。真人偵測請以 native 或 json 模式啟動。'
    : '原版 OpenPose · BODY_25 · 需要可信關節與連續有效影格';
  get('people').textContent = state.people_count + ' 人';
  let status = state.status;
  if (state.stale) status += ' · 尚未收到新影格，已靜音';
  else if (state.candidate !== null) status += ` · ${state.presets[state.candidate].name} · 距離 ${state.score}`;
  else status += ' · 尚未符合指定姿勢';
  get('status').textContent = status;
  get('progress').style.width = (state.stale ? 0 : state.progress * 100) + '%';
  [...get('presets').children].forEach((row, index) => {
    row.classList.toggle('active', index === state.active);
    row.querySelector('.hz').textContent = state.presets[index].frequency + ' Hz';
  });
  if (state.active !== null && state.active !== selected) {
    selected = state.active;
    changeSand(selected);
  }
  drawPeople(state);
  updateAudio();
  if (state.mode === 'native' && !state.stale && !pendingFrame && performance.now() - lastFrameFetch > 160) {
    pendingFrame = true;
    lastFrameFetch = performance.now();
    fetch('/api/frame.jpg', { signal: AbortSignal.timeout(1000) })
      .then(async response => {
        if (response.status !== 200) return;
        const url = URL.createObjectURL(await response.blob());
        const img = get('video');
        const old = img.dataset.url;
        img.src = url;
        img.dataset.url = url;
        img.hidden = false;
        if (old) URL.revokeObjectURL(old);
      }).catch(() => { get('video').hidden = true; })
      .finally(() => { pendingFrame = false; });
  } else if (state.stale) get('video').hidden = true;
}

async function poll() {
  try {
    const response = await fetch('/api/state', { signal: AbortSignal.timeout(1000) });
    if (!response.ok) throw new Error();
    latest = await response.json();
    receivedAt = performance.now();
    render(latest);
  } catch {
    latest = null;
    mute();
    get('status').textContent = '本機服務中斷，請檢查啟動視窗。';
    get('video').hidden = true;
  } finally {
    setTimeout(poll, 80);
  }
}
setInterval(() => {
  if (performance.now() - receivedAt > 700) mute();
}, 100);
document.addEventListener('visibilitychange', () => {
  if (document.hidden) mute();
});
window.addEventListener('pagehide', mute);
get('fullscreen').onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    get('notice').textContent = '請使用瀏覽器選單進入全螢幕。';
  }
};
poll();
