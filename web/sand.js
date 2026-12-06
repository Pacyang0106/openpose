const particleCount = 7600;
const resolution = 620;
const colors = ['#ab9162', '#ccac73', '#edd29c', '#fae4ba'];
const canvas = document.querySelector('#sand');
const context = canvas.getContext('2d', { alpha: false });
canvas.width = canvas.height = resolution;

function sampleNodes([n, m], count) {
  const points = [];
  const a = n * Math.PI;
  const b = m * Math.PI;
  while (points.length < count) {
    const x = Math.random();
    const y = Math.random();
    const cosAX = Math.cos(a * x);
    const cosBX = Math.cos(b * x);
    const cosAY = Math.cos(a * y);
    const cosBY = Math.cos(b * y);
    const value = cosAX * cosBY - cosBX * cosAY;
    const dx = -a * Math.sin(a * x) * cosBY + b * Math.sin(b * x) * cosAY;
    const dy = -b * cosAX * Math.sin(b * y) + a * cosBX * Math.sin(a * y);
    if (Math.abs(value) < 0.005 * Math.hypot(dx, dy) && Math.hypot(dx, dy) > 0.4) {
      points.push([x, y]);
    }
  }
  return points;
}

let activeMode = 0;
let lastFrame = 0;
let changedAt = -Infinity;
let targets = [];
let particles = [];

export function prepareSand(modes) {
  targets = modes.map(mode => sampleNodes(mode, particleCount));
  particles = targets[0].map(([x, y], index) => ({
    x, y, vx: 0, vy: 0,
    drift: index % 13 === 0,
    size: 0.58 + Math.random() * 0.94,
    color: colors[index % colors.length],
  }));
  particles.forEach(particle => {
    if (particle.drift) {
      particle.x = Math.random();
      particle.y = Math.random();
    }
  });
  requestAnimationFrame(draw);
}

export function changeSand(index) {
  if (activeMode === index) return;
  activeMode = index;
  changedAt = performance.now();
  for (const particle of particles) {
    particle.vx = (Math.random() - 0.5) * 0.25;
    particle.vy = (Math.random() - 0.5) * 0.25;
  }
}

function draw(now) {
  const dt = Math.min((now - (lastFrame || now)) / 1000, 0.033);
  lastFrame = now;
  const scatter = Math.exp(-(now - changedAt) / 340);
  const damping = Math.exp(-8 * dt);
  const destinations = targets[activeMode];
  context.fillStyle = '#202218';
  context.fillRect(0, 0, resolution, resolution);
  for (let i = 0; i < particles.length; i++) {
    const particle = particles[i];
    const [targetX, targetY] = destinations[i];
    const attraction = particle.drift ? 0 : 6.5 * (1 - scatter);
    particle.vx = (particle.vx + ((targetX - particle.x) * attraction + (Math.random() - 0.5) * (0.1 + scatter * 4)) * dt) * damping;
    particle.vy = (particle.vy + ((targetY - particle.y) * attraction + (Math.random() - 0.5) * (0.1 + scatter * 4)) * dt) * damping;
    particle.x = Math.max(0, Math.min(1, particle.x + particle.vx * dt));
    particle.y = Math.max(0, Math.min(1, particle.y + particle.vy * dt));
    context.fillStyle = particle.color;
    context.globalAlpha = particle.drift ? 0.34 : 0.76;
    context.fillRect(14 + particle.x * (resolution - 28), 14 + particle.y * (resolution - 28), particle.size, particle.size);
  }
  context.globalAlpha = 1;
  requestAnimationFrame(draw);
}

export function drawThumbnail(canvas, index) {
  const context = canvas.getContext('2d');
  context.fillStyle = '#e9bd78';
  context.globalAlpha = 0.72;
  for (const [x, y] of targets[index].slice(0, 650)) {
    context.fillRect(4 + x * 48, 4 + y * 48, 1, 1);
  }
}
