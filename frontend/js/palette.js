// Colour palettes: metric scores, seasons and metric metadata.

export const METRICS = {
  comfort: { label: '综合舒适度', field: 'comfort_score' },
  temp: { label: '温度分', field: 'temp_score' },
  insulation: { label: '保暖分', field: 'insulation_score' },
  ventilation: { label: '通风分', field: 'ventilation_score' },
};

const STOPS = [
  { at: 0, rgb: [214, 69, 69] },    // red
  { at: 50, rgb: [232, 197, 71] },  // amber
  { at: 100, rgb: [76, 175, 80] },  // green
];

function toHex(rgb) {
  return '#' + rgb.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
}

/** Map a 0-100 score onto a red -> amber -> green colour. */
export function scoreColor(score) {
  const value = Math.max(0, Math.min(100, Number(score) || 0));
  for (let i = 0; i < STOPS.length - 1; i += 1) {
    const a = STOPS[i];
    const b = STOPS[i + 1];
    if (value <= b.at) {
      const t = (value - a.at) / (b.at - a.at);
      return toHex(a.rgb.map((v, k) => v + (b.rgb[k] - v) * t));
    }
  }
  return toHex(STOPS[STOPS.length - 1].rgb);
}

export const SEASON_PALETTE = {
  spring: {
    sky: '#cfe8f7', lawn: '#7cc26b', tree: '#5fa85a', shrub: '#6fb86a',
    flower: '#e87a9a', light: 1.05, sun: '#fff4d6', ground: '#b9c7a8',
  },
  summer: {
    sky: '#a9d8f5', lawn: '#4f9d4a', tree: '#2f7d3a', shrub: '#3f8f45',
    flower: '#f2c14e', light: 1.15, sun: '#fffbe8', ground: '#a8b89a',
  },
  autumn: {
    sky: '#f0dcc0', lawn: '#a8a15a', tree: '#c9722c', shrub: '#9c8a4a',
    flower: '#d9822b', light: 0.95, sun: '#ffe2b8', ground: '#b5aa8c',
  },
  winter: {
    sky: '#e6eef5', lawn: '#e8eef2', tree: '#8a9aa6', shrub: '#9aa7ae',
    flower: '#dfe6ea', light: 0.85, sun: '#f2f6ff', ground: '#d5dde3',
  },
};

export function seasonPalette(seasonId) {
  return SEASON_PALETTE[seasonId] || SEASON_PALETTE.spring;
}
