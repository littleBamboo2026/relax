// Thin fetch wrappers around the relax JSON API.

async function parse(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `HTTP ${response.status}`);
  }
  return data;
}

async function getJSON(path) {
  const response = await fetch(path, { headers: { Accept: 'application/json' } });
  return parse(response);
}

async function postJSON(path, body) {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body),
  });
  return parse(response);
}

export const api = {
  health: () => getJSON('/api/health'),
  villa: () => getJSON('/api/villa'),
  seasons: () => getJSON('/api/seasons'),
  comfort: (season) => getJSON(`/api/comfort?season=${encodeURIComponent(season)}`),
  room: (id) => getJSON(`/api/rooms/${encodeURIComponent(id)}`),
  simulate: (season, overrides) => postJSON('/api/comfort/simulate', { season, overrides }),
};
