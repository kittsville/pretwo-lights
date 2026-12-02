const white = chroma('white');
const black = chroma('black');
const statusBar = document.getElementById('status');
const state = document.getElementById('state');
const picker = document.getElementById('custom-color');

const addStatus = statusText => {
  const status = document.createElement('em');
  status.textContent = statusText;
  statusBar.appendChild(status);

  setTimeout(() => { status.classList.add('disappearing'); }, 2000);
  setTimeout(() => { statusBar.removeChild(status); }, 3000);
};

const post = url => fetch(url, { method: 'POST' })
  .then(response => {
    addStatus(response.ok ? 'OK' : response.statusText);
    if (response.ok) {
      updateState();
    }
  })
  .catch(error => addStatus('Error: ' + error));

const sendColor = color => {
  fetch('lights', {
    method: 'POST',
    body: JSON.stringify({ color }),
    headers: { 'Content-Type': 'application/json' },
  })
    .then(response => {
      addStatus(response.ok ? 'OK' : response.statusText);
      if (response.ok) {
        updateState();
      }
    })
    .catch(error => addStatus('Error: ' + error));
};

let pickerTimer = null;
picker.addEventListener('input', event => {
  const value = event.target.value;
  clearTimeout(pickerTimer);
  pickerTimer = setTimeout(() => sendColor(value), 200);
});
picker.addEventListener('change', event => {
  clearTimeout(pickerTimer);
  sendColor(event.target.value);
});

document.querySelectorAll('button[animation]').forEach(button => {
  button.addEventListener('click', () => {
    post('scene/' + button.getAttribute('animation'));
    button.blur();
  });
});

document.getElementById('random').addEventListener('click', () => post('random'));
document.getElementById('on').addEventListener('click', () => post('on'));
document.getElementById('off').addEventListener('click', () => post('off'));

document.querySelectorAll('button[colors]').forEach(button => {
  const color = chroma(button.getAttribute('colors')).hex();
  button.addEventListener('click', () => {
    sendColor(color);
    button.blur();
  });
});

document.querySelectorAll('button[colors]').forEach(button => {
  const color = chroma(button.getAttribute('colors'));
  button.style.backgroundColor = color.css();
  button.style.color = chroma.contrast(color, white) > chroma.contrast(color, black) ? white.css() : black.css();
  button.style.border = 'none';
});

document.getElementById('on').style.backgroundColor = white.css();
document.getElementById('on').style.color = black.css();
document.getElementById('off').style.backgroundColor = black.css();
document.getElementById('off').style.color = white.css();
document.getElementById('off').style.border = 'none';

const updateState = () => {
  fetch('state')
    .then(response => response.json())
    .then(data => {
      const when = data.lastModified
        ? new Date(data.lastModified * 1000).toLocaleString()
        : 'unknown';
      let colour = 'none';
      if (data.color) {
        const hue = data.color.h;
        const sat = Math.round(data.color.s / 10);
        const val = Math.round(data.color.v / 10);
        colour = `hsl(${hue}, ${sat}%, ${val}%)`;
      }
      state.innerHTML = `
        <span>Power: ${data.on ? 'on' : 'off'}</span>
        <span>Mode: ${data.mode || 'unknown'}</span>
        <span>Colour: ${colour}</span>
        <span>Last modified: ${when}</span>`;
    })
    .catch(error => addStatus('Error: ' + error));
};

updateState();
