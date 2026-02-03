import { useState, useEffect } from 'react';
import FilterPanel from './components/FilterPanel';
import OptionsTable from './components/OptionsTable';
import { syncTickers, getTickerCount, searchOptions } from './services/api';

function App() {
  const [options, setOptions] = useState([]);
  const [stocksScanned, setStocksScanned] = useState(0);
  const [loading, setLoading] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState(null);
  const [tickerCount, setTickerCount] = useState(0);

  useEffect(() => {
    loadTickerCount();
  }, []);

  const loadTickerCount = async () => {
    try {
      const data = await getTickerCount();
      setTickerCount(data.count);
    } catch (err) {
      console.error('Failed to load ticker count:', err);
    }
  };

  const handleSync = async () => {
    setSyncing(true);
    setError(null);
    try {
      const result = await syncTickers();
      setTickerCount(result.total_fetched);
      alert(`Synced ${result.total_fetched} tickers (${result.inserted} new, ${result.updated} updated)`);
    } catch (err) {
      setError('Failed to sync tickers: ' + err.message);
    } finally {
      setSyncing(false);
    }
  };

  const handleSearch = async (filters) => {
    setLoading(true);
    setError(null);
    try {
      const result = await searchOptions(filters);
      setOptions(result.results);
      setStocksScanned(result.stocks_scanned);
    } catch (err) {
      setError(err.message);
      setOptions([]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-100">
      <header className="bg-white shadow">
        <div className="max-w-7xl mx-auto px-4 py-4 flex justify-between items-center">
          <h1 className="text-2xl font-bold text-gray-900">Options Explorer</h1>
          <div className="flex items-center gap-4">
            <span className="text-sm text-gray-600">
              {tickerCount.toLocaleString()} tickers in database
            </span>
            <button
              onClick={handleSync}
              disabled={syncing}
              className="bg-gray-600 text-white px-4 py-2 rounded-md hover:bg-gray-700 disabled:bg-gray-400"
            >
              {syncing ? 'Syncing...' : 'Sync Tickers'}
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-6">
        {error && (
          <div className="mb-4 bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          <div className="lg:col-span-1">
            <FilterPanel onSearch={handleSearch} loading={loading} />
          </div>
          <div className="lg:col-span-3">
            <OptionsTable options={options} stocksScanned={stocksScanned} />
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
