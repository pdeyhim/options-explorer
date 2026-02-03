import { useState } from 'react';
import ChartModal from './ChartModal';

export default function OptionsTable({ options, stocksScanned }) {
  const [sortConfig, setSortConfig] = useState({ key: null, direction: 'asc' });
  const [selectedSymbol, setSelectedSymbol] = useState(null);
  const [tickerFilter, setTickerFilter] = useState(null);
  const [yieldPopup, setYieldPopup] = useState(null);

  // Calculate days to expiry from expiration date string
  const getDaysToExpiry = (expirationStr) => {
    const expDate = new Date(expirationStr);
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const diffTime = expDate - today;
    return Math.ceil(diffTime / (1000 * 60 * 60 * 24));
  };

  // Calculate annualized yield
  const getAnnualizedYield = (yieldPct, daysToExpiry) => {
    if (daysToExpiry <= 0) return 0;
    return (yieldPct / daysToExpiry) * 365;
  };

  // Get unique tickers from options
  const uniqueTickers = [...new Set(options.map(o => o.underlying))].sort();

  // Filter by ticker if selected
  const filteredOptions = tickerFilter
    ? options.filter(o => o.underlying === tickerFilter)
    : options;

  const sortedOptions = [...filteredOptions].sort((a, b) => {
    if (!sortConfig.key) return 0;

    let aVal = a[sortConfig.key];
    let bVal = b[sortConfig.key];

    if (typeof aVal === 'string') {
      aVal = aVal.toLowerCase();
      bVal = bVal.toLowerCase();
    }

    if (aVal < bVal) return sortConfig.direction === 'asc' ? -1 : 1;
    if (aVal > bVal) return sortConfig.direction === 'asc' ? 1 : -1;
    return 0;
  });

  const handleSort = (key) => {
    setSortConfig((prev) => ({
      key,
      direction: prev.key === key && prev.direction === 'asc' ? 'desc' : 'asc',
    }));
  };

  const SortableHeader = ({ label, sortKey }) => (
    <th
      onClick={() => handleSort(sortKey)}
      className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider cursor-pointer hover:bg-gray-100"
    >
      <div className="flex items-center gap-1">
        {label}
        {sortConfig.key === sortKey && (
          <span>{sortConfig.direction === 'asc' ? '↑' : '↓'}</span>
        )}
      </div>
    </th>
  );

  if (options.length === 0) {
    return (
      <div className="bg-white rounded-lg shadow p-6 text-center text-gray-500">
        No options found. Adjust your filters and try again.
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg shadow overflow-hidden">
      <div className="px-4 py-3 border-b border-gray-200 flex justify-between items-center">
        <h2 className="text-lg font-semibold">Options Results</h2>
        <span className="text-sm text-gray-500">
          {tickerFilter ? `${sortedOptions.length} of ` : ''}{options.length} options | {stocksScanned} stocks
        </span>
      </div>

      {/* Ticker Filter Chips */}
      {uniqueTickers.length > 1 && (
        <div className="px-4 py-2 border-b border-gray-200 bg-gray-50 flex flex-wrap gap-2 items-center">
          <span className="text-sm text-gray-600 mr-1">Filter:</span>
          <button
            onClick={() => setTickerFilter(null)}
            className={`px-3 py-1 text-sm rounded-full transition-colors ${
              tickerFilter === null
                ? 'bg-blue-600 text-white'
                : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
            }`}
          >
            All
          </button>
          {uniqueTickers.map(ticker => (
            <button
              key={ticker}
              onClick={() => setTickerFilter(tickerFilter === ticker ? null : ticker)}
              className={`px-3 py-1 text-sm rounded-full transition-colors ${
                tickerFilter === ticker
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
              }`}
            >
              {ticker}
            </button>
          ))}
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <SortableHeader label="Ticker" sortKey="underlying" />
              <SortableHeader label="Price" sortKey="underlying_price" />
              <SortableHeader label="Type" sortKey="option_type" />
              <SortableHeader label="Strike" sortKey="strike" />
              <SortableHeader label="Expiration" sortKey="expiration" />
              <SortableHeader label="Bid" sortKey="bid" />
              <SortableHeader label="Ask" sortKey="ask" />
              <SortableHeader label="Volume" sortKey="volume" />
              <SortableHeader label="OI" sortKey="open_interest" />
              <SortableHeader label="IV" sortKey="implied_volatility" />
              <SortableHeader label="OTM %" sortKey="otm_percent" />
              <SortableHeader label="Prob OTM" sortKey="prob_otm" />
              <SortableHeader label="Yield %" sortKey="premium_yield" />
              <SortableHeader label="Div %" sortKey="dividend_yield" />
              <SortableHeader label="HV20" sortKey="hv_20" />
              <SortableHeader label="HV %" sortKey="hv_percentile" />
              <SortableHeader label="IV %" sortKey="iv_percentile" />
              <SortableHeader label="Earnings" sortKey="next_earnings_date" />
            </tr>
          </thead>
          <tbody className="bg-white divide-y divide-gray-200">
            {sortedOptions.map((option, index) => (
              <tr key={index} className="hover:bg-gray-50">
                <td className="px-4 py-3 whitespace-nowrap font-medium">
                  <button
                    onClick={() => setSelectedSymbol(option.underlying)}
                    className="text-blue-600 hover:text-blue-800 hover:underline cursor-pointer"
                  >
                    {option.underlying}
                  </button>
                </td>
                <td className="px-4 py-3 whitespace-nowrap text-gray-700">
                  ${option.underlying_price.toFixed(2)}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  <span
                    className={`px-2 py-1 text-xs rounded-full ${
                      option.option_type === 'call'
                        ? 'bg-green-100 text-green-800'
                        : 'bg-red-100 text-red-800'
                    }`}
                  >
                    {option.option_type.toUpperCase()}
                  </span>
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  ${option.strike.toFixed(2)}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">{option.expiration}</td>
                <td className="px-4 py-3 whitespace-nowrap">
                  ${option.bid.toFixed(2)}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  ${option.ask.toFixed(2)}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {option.volume.toLocaleString()}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {option.open_interest.toLocaleString()}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {option.implied_volatility
                    ? `${(option.implied_volatility * 100).toFixed(1)}%`
                    : '-'}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  <span
                    className={
                      option.otm_percent > 0
                        ? 'text-blue-600'
                        : option.otm_percent < 0
                        ? 'text-orange-600'
                        : ''
                    }
                  >
                    {option.otm_percent.toFixed(1)}%
                  </span>
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {option.prob_otm != null
                    ? `${(option.prob_otm * 100).toFixed(1)}%`
                    : '-'}
                </td>
                <td className="px-4 py-3 whitespace-nowrap font-medium">
                  <button
                    onClick={() => setYieldPopup(option)}
                    className="text-green-600 hover:text-green-800 hover:underline cursor-pointer"
                  >
                    {option.premium_yield.toFixed(2)}%
                  </button>
                </td>
                <td className="px-4 py-3 whitespace-nowrap text-purple-600">
                  {option.dividend_yield != null
                    ? `${(option.dividend_yield * 100).toFixed(2)}%`
                    : '-'}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {option.hv_20 != null ? `${option.hv_20.toFixed(1)}%` : '-'}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {option.hv_percentile != null ? (
                    <span className={
                      option.hv_percentile > 80 ? 'text-red-600 font-medium' :
                      option.hv_percentile < 20 ? 'text-green-600 font-medium' : ''
                    }>
                      {option.hv_percentile.toFixed(0)}
                    </span>
                  ) : '-'}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {option.iv_percentile != null ? (
                    <span className={
                      option.iv_percentile > 80 ? 'text-red-600 font-medium' :
                      option.iv_percentile < 20 ? 'text-green-600 font-medium' : ''
                    }>
                      {option.iv_percentile.toFixed(0)}
                    </span>
                  ) : '-'}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">
                  {option.next_earnings_date ? (
                    <span className={option.earnings_before_expiry ? 'text-red-600' : 'text-gray-600'}>
                      {option.next_earnings_date}
                    </span>
                  ) : '-'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* TradingView Chart Modal */}
      {selectedSymbol && (
        <ChartModal
          symbol={selectedSymbol}
          onClose={() => setSelectedSymbol(null)}
        />
      )}

      {/* Annualized Yield Popup */}
      {yieldPopup && (
        <div className="fixed inset-0 z-50 overflow-y-auto">
          <div
            className="fixed inset-0 bg-black bg-opacity-30 transition-opacity"
            onClick={() => setYieldPopup(null)}
          />
          <div className="flex min-h-full items-center justify-center p-4">
            <div className="relative bg-white rounded-lg shadow-xl w-full max-w-sm p-6">
              <button
                onClick={() => setYieldPopup(null)}
                className="absolute top-3 right-3 text-gray-400 hover:text-gray-600 text-xl font-bold"
              >
                &times;
              </button>

              <h3 className="text-lg font-semibold text-gray-900 mb-4">
                {yieldPopup.underlying} ${yieldPopup.strike} {yieldPopup.option_type.toUpperCase()}
              </h3>

              <div className="space-y-3">
                <div className="flex justify-between border-b pb-2">
                  <span className="text-gray-600">Expiration:</span>
                  <span className="font-medium">{yieldPopup.expiration}</span>
                </div>
                <div className="flex justify-between border-b pb-2">
                  <span className="text-gray-600">Days to Expiry:</span>
                  <span className="font-medium">{getDaysToExpiry(yieldPopup.expiration)}</span>
                </div>
                <div className="flex justify-between border-b pb-2">
                  <span className="text-gray-600">Premium (Bid):</span>
                  <span className="font-medium">${yieldPopup.bid.toFixed(2)}</span>
                </div>
                <div className="flex justify-between border-b pb-2">
                  <span className="text-gray-600">Stock Price:</span>
                  <span className="font-medium">${yieldPopup.underlying_price.toFixed(2)}</span>
                </div>
                <div className="flex justify-between border-b pb-2">
                  <span className="text-gray-600">Period Yield:</span>
                  <span className="font-medium text-green-600">{yieldPopup.premium_yield.toFixed(2)}%</span>
                </div>
                <div className="flex justify-between pt-2">
                  <span className="text-gray-800 font-semibold">Annualized Yield:</span>
                  <span className="font-bold text-green-600 text-lg">
                    {getAnnualizedYield(yieldPopup.premium_yield, getDaysToExpiry(yieldPopup.expiration)).toFixed(2)}%
                  </span>
                </div>
              </div>

              <div className="mt-4 pt-3 border-t text-xs text-gray-500">
                Formula: (Yield ÷ Days) × 365
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
