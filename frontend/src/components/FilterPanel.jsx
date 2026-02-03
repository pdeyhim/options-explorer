import { useState } from 'react';

export default function FilterPanel({ onSearch, loading }) {
  const [filters, setFilters] = useState({
    min_volume: 1000,
    min_price: 20,
    expiry_min_days: 30,
    expiry_max_days: 40,
    min_otm_percent: '',
    max_otm_percent: '',
    min_prob_otm: '',
    max_prob_otm: '',
    min_eps: '',
    max_eps: '',
    min_market_cap: '',
    max_market_cap: '',
    option_type: '',
    ticker: '',
    min_yield: '',
    max_yield: '',
    min_bid: '',
    max_bid: '',
    min_ask: '',
    max_ask: '',
  });

  const handleChange = (e) => {
    const { name, value } = e.target;
    // Don't convert string fields to numbers
    const stringFields = ['option_type', 'ticker'];
    setFilters((prev) => ({
      ...prev,
      [name]: stringFields.includes(name) ? value : (value === '' ? '' : Number(value)),
    }));
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    // Convert empty strings to null for optional filters
    const searchFilters = {
      min_volume: filters.min_volume,
      min_price: filters.min_price,
      expiry_min_days: filters.expiry_min_days,
      expiry_max_days: filters.expiry_max_days,
      min_otm_percent: filters.min_otm_percent === '' ? null : filters.min_otm_percent,
      max_otm_percent: filters.max_otm_percent === '' ? null : filters.max_otm_percent,
      min_prob_otm: filters.min_prob_otm === '' ? null : filters.min_prob_otm,
      max_prob_otm: filters.max_prob_otm === '' ? null : filters.max_prob_otm,
      min_eps: filters.min_eps === '' ? null : filters.min_eps,
      max_eps: filters.max_eps === '' ? null : filters.max_eps,
      min_market_cap: filters.min_market_cap === '' ? null : filters.min_market_cap,
      max_market_cap: filters.max_market_cap === '' ? null : filters.max_market_cap,
      option_type: filters.option_type === '' ? null : filters.option_type,
      ticker: filters.ticker === '' ? null : filters.ticker,
      min_yield: filters.min_yield === '' ? null : filters.min_yield,
      max_yield: filters.max_yield === '' ? null : filters.max_yield,
      min_bid: filters.min_bid === '' ? null : filters.min_bid,
      max_bid: filters.max_bid === '' ? null : filters.max_bid,
      min_ask: filters.min_ask === '' ? null : filters.min_ask,
      max_ask: filters.max_ask === '' ? null : filters.max_ask,
    };
    onSearch(searchFilters);
  };

  return (
    <div className="bg-white rounded-lg shadow p-6">
      <h2 className="text-lg font-semibold mb-4">Search Filters</h2>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Min Volume
            </label>
            <input
              type="number"
              name="min_volume"
              value={filters.min_volume}
              onChange={handleChange}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Min Price ($)
            </label>
            <input
              type="number"
              name="min_price"
              value={filters.min_price}
              onChange={handleChange}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Expiry Min Days
            </label>
            <input
              type="number"
              name="expiry_min_days"
              value={filters.expiry_min_days}
              onChange={handleChange}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Expiry Max Days
            </label>
            <input
              type="number"
              name="expiry_max_days"
              value={filters.expiry_max_days}
              onChange={handleChange}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Min OTM %
            </label>
            <input
              type="number"
              name="min_otm_percent"
              value={filters.min_otm_percent}
              onChange={handleChange}
              placeholder="e.g. 5"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Max OTM %
            </label>
            <input
              type="number"
              name="max_otm_percent"
              value={filters.max_otm_percent}
              onChange={handleChange}
              placeholder="e.g. 20"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Min Prob OTM
            </label>
            <input
              type="number"
              name="min_prob_otm"
              value={filters.min_prob_otm}
              onChange={handleChange}
              step="0.01"
              placeholder="e.g. 0.7"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Max Prob OTM
            </label>
            <input
              type="number"
              name="max_prob_otm"
              value={filters.max_prob_otm}
              onChange={handleChange}
              step="0.01"
              placeholder="e.g. 0.9"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </div>

        <h3 className="text-md font-medium text-gray-800 mt-4 mb-2">Options</h3>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Type
            </label>
            <select
              name="option_type"
              value={filters.option_type}
              onChange={handleChange}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All</option>
              <option value="call">Call</option>
              <option value="put">Put</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Ticker
            </label>
            <input
              type="text"
              name="ticker"
              value={filters.ticker}
              onChange={handleChange}
              placeholder="e.g. AAPL"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Min Yield %
            </label>
            <input
              type="number"
              name="min_yield"
              value={filters.min_yield}
              onChange={handleChange}
              step="0.1"
              placeholder="e.g. 1"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Max Yield %
            </label>
            <input
              type="number"
              name="max_yield"
              value={filters.max_yield}
              onChange={handleChange}
              step="0.1"
              placeholder="e.g. 10"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Min Bid
            </label>
            <input
              type="number"
              name="min_bid"
              value={filters.min_bid}
              onChange={handleChange}
              step="0.01"
              placeholder="e.g. 0.50"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Max Bid
            </label>
            <input
              type="number"
              name="max_bid"
              value={filters.max_bid}
              onChange={handleChange}
              step="0.01"
              placeholder="e.g. 5.00"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Min Ask
            </label>
            <input
              type="number"
              name="min_ask"
              value={filters.min_ask}
              onChange={handleChange}
              step="0.01"
              placeholder="e.g. 0.50"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Max Ask
            </label>
            <input
              type="number"
              name="max_ask"
              value={filters.max_ask}
              onChange={handleChange}
              step="0.01"
              placeholder="e.g. 5.00"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </div>

        <h3 className="text-md font-medium text-gray-800 mt-4 mb-2">Fundamentals</h3>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Min EPS
            </label>
            <input
              type="number"
              name="min_eps"
              value={filters.min_eps}
              onChange={handleChange}
              step="0.1"
              placeholder="e.g. 1"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Max EPS
            </label>
            <input
              type="number"
              name="max_eps"
              value={filters.max_eps}
              onChange={handleChange}
              step="0.1"
              placeholder="e.g. 50"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Min Market Cap
            </label>
            <input
              type="number"
              name="min_market_cap"
              value={filters.min_market_cap}
              onChange={handleChange}
              placeholder="e.g. 1000000000"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <span className="text-xs text-gray-500">1B = 1000000000</span>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Max Market Cap
            </label>
            <input
              type="number"
              name="max_market_cap"
              value={filters.max_market_cap}
              onChange={handleChange}
              placeholder="e.g. 50000000000"
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <span className="text-xs text-gray-500">50B = 50000000000</span>
          </div>
        </div>
        <button
          type="submit"
          disabled={loading}
          className="w-full bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-blue-400 disabled:cursor-not-allowed"
        >
          {loading ? 'Searching...' : 'Search Options'}
        </button>
      </form>
    </div>
  );
}
