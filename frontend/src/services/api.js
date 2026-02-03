const API_BASE = '/api';

export async function syncTickers() {
  const response = await fetch(`${API_BASE}/tickers/sync`);
  if (!response.ok) {
    throw new Error('Failed to sync tickers');
  }
  return response.json();
}

export async function getTickers(skip = 0, limit = 100, search = '') {
  const params = new URLSearchParams({ skip, limit });
  if (search) {
    params.append('search', search);
  }
  const response = await fetch(`${API_BASE}/tickers?${params}`);
  if (!response.ok) {
    throw new Error('Failed to fetch tickers');
  }
  return response.json();
}

export async function getTickerCount() {
  const response = await fetch(`${API_BASE}/tickers/count`);
  if (!response.ok) {
    throw new Error('Failed to get ticker count');
  }
  return response.json();
}

export async function searchOptions(filters) {
  const response = await fetch(`${API_BASE}/options/search`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(filters),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || 'Failed to search options');
  }
  return response.json();
}

export async function getOptionsChain(symbol) {
  const response = await fetch(`${API_BASE}/options/chain/${symbol}`);
  if (!response.ok) {
    throw new Error('Failed to fetch options chain');
  }
  return response.json();
}
