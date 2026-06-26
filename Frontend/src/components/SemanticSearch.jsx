import React, { useState } from 'react';
import axios from 'axios';

const SemanticSearch = () => {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [searched, setSearched] = useState(false);

  const API_URL = import.meta.env.VITE_API_URL || '';

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;

    setLoading(true);
    setError(null);
    setSearched(true);

    try {
      const { data } = await axios.get(`${API_URL}/api/search`, {
        params: { q: query }
      });
      setResults(data);
    } catch (err) {
      console.error(err);
      setError(err.response?.data?.detail || 'Failed to perform semantic search.');
    } finally {
      setLoading(false);
    }
  };

  // Helper to generate different pastel background colors for tags
  const getTagStyle = (tag) => {
    const hash = tag.split('').reduce((acc, char) => acc + char.charCodeAt(0), 0);
    const colors = [
      { bg: 'rgba(56, 189, 248, 0.15)', text: '#38bdf8', border: 'rgba(56, 189, 248, 0.3)' },
      { bg: 'rgba(129, 140, 248, 0.15)', text: '#818cf8', border: 'rgba(129, 140, 248, 0.3)' },
      { bg: 'rgba(52, 211, 153, 0.15)', text: '#34d399', border: 'rgba(52, 211, 153, 0.3)' },
      { bg: 'rgba(251, 191, 36, 0.15)', text: '#fbbf24', border: 'rgba(251, 191, 36, 0.3)' },
      { bg: 'rgba(244, 63, 94, 0.15)', text: '#f43f5e', border: 'rgba(244, 63, 94, 0.3)' },
    ];
    return colors[hash % colors.length];
  };

  return (
    <div style={{ width: '100%', background: '#1e293b', padding: '25px', borderRadius: '16px', border: '1px solid #334155', marginTop: '30px' }}>
      <h3 style={{ marginBottom: '5px', display: 'flex', alignItems: 'center', gap: '8px' }}>
        <span>🔍</span> Semantic AI Search
      </h3>
      <p style={{ color: '#94a3b8', fontSize: '13px', marginBottom: '20px' }}>
        Search your shortened links by concepts, keywords, or topics (e.g., "coding tutorials", "ai research", or "social media tools").
      </p>

      <form onSubmit={handleSearch} style={{ display: 'flex', gap: '10px', marginBottom: '20px' }}>
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search links semantically..."
          required
          style={{
            flex: 1,
            padding: '12px 16px',
            borderRadius: '8px',
            background: '#0f172a',
            border: '1px solid #334155',
            color: 'white',
            outline: 'none',
            fontSize: '14px',
            transition: 'border-color 0.2s'
          }}
          onFocus={(e) => e.target.style.borderColor = '#38bdf8'}
          onBlur={(e) => e.target.style.borderColor = '#334155'}
        />
        <button
          type="submit"
          disabled={loading}
          style={{
            padding: '12px 24px',
            background: loading ? '#475569' : 'linear-gradient(to right, #38bdf8, #818cf8)',
            border: 'none',
            borderRadius: '8px',
            color: 'white',
            cursor: loading ? 'not-allowed' : 'pointer',
            fontWeight: 'bold',
            fontSize: '14px',
            transition: 'opacity 0.2s'
          }}
          onMouseEnter={(e) => e.target.style.opacity = '0.9'}
          onMouseLeave={(e) => e.target.style.opacity = '1'}
        >
          {loading ? 'Searching...' : 'Search'}
        </button>
      </form>

      {error && (
        <div style={{
          marginBottom: '20px',
          padding: '12px',
          background: 'rgba(239, 68, 68, 0.1)',
          border: '1px solid #ef4444',
          borderRadius: '8px',
          color: '#fca5a5',
          fontSize: '14px'
        }}>
          {error}
        </div>
      )}

      {loading && (
        <div style={{ textAlign: 'center', padding: '30px 0', color: '#94a3b8' }}>
          <div style={{
            display: 'inline-block',
            width: '30px',
            height: '30px',
            border: '3px solid rgba(56, 189, 248, 0.2)',
            borderTopColor: '#38bdf8',
            borderRadius: '50%',
            animation: 'spin 1s linear infinite',
            marginBottom: '10px'
          }} />
          <div>Scanning database vectors...</div>
          <style>{`
            @keyframes spin {
              0% { transform: rotate(0deg); }
              100% { transform: rotate(360deg); }
            }
          `}</style>
        </div>
      )}

      {!loading && searched && results.length === 0 && (
        <div style={{ textAlign: 'center', padding: '30px 0', color: '#94a3b8', background: '#0f172a', borderRadius: '12px', border: '1px solid #334155' }}>
          No matching links found. Try a different query or shorten more URLs first!
        </div>
      )}

      {!loading && results.length > 0 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '15px' }}>
          {results.map((item) => (
            <div
              key={item.shortCode}
              style={{
                background: '#0f172a',
                padding: '18px',
                borderRadius: '12px',
                border: '1px solid #334155',
                transition: 'transform 0.2s, border-color 0.2s',
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.transform = 'translateY(-2px)';
                e.currentTarget.style.borderColor = '#475569';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.transform = 'translateY(0)';
                e.currentTarget.style.borderColor = '#334155';
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '8px', flexWrap: 'wrap', gap: '10px' }}>
                <a
                  href={item.shortUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{
                    color: '#38bdf8',
                    fontWeight: '700',
                    fontSize: '16px',
                    textDecoration: 'none',
                    wordBreak: 'break-all'
                  }}
                >
                  /{item.shortCode}
                </a>
                
                <span style={{
                  background: 'rgba(52, 211, 153, 0.15)',
                  color: '#34d399',
                  padding: '3px 8px',
                  borderRadius: '12px',
                  fontSize: '11px',
                  fontWeight: 'bold',
                  border: '1px solid rgba(52, 211, 153, 0.3)'
                }}>
                  {(item.score * 100).toFixed(0)}% match
                </span>
              </div>

              <div style={{ color: '#94a3b8', fontSize: '12px', wordBreak: 'break-all', marginBottom: '10px' }}>
                Original: <span style={{ color: '#cbd5e1' }}>{item.originalUrl}</span>
              </div>

              {item.summary ? (
                <div style={{ background: '#1e293b', padding: '12px', borderRadius: '8px', fontSize: '13.5px', color: '#e2e8f0', borderLeft: '3px solid #818cf8', marginBottom: '12px', lineHeight: '1.4' }}>
                  {item.summary}
                </div>
              ) : (
                <div style={{ background: '#1e293b', padding: '12px', borderRadius: '8px', fontSize: '12px', color: '#94a3b8', fontStyle: 'italic', marginBottom: '12px' }}>
                  {item.aiStatus === 'processing' || item.aiStatus === 'pending' 
                    ? '🤖 AI is currently summarizing this webpage...' 
                    : 'No AI summary available for this webpage.'}
                </div>
              )}

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
                {item.tags && item.tags.length > 0 ? (
                  <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                    {item.tags.map((tag) => {
                      const style = getTagStyle(tag);
                      return (
                        <span
                          key={tag}
                          style={{
                            background: style.bg,
                            color: style.text,
                            border: `1px solid ${style.border}`,
                            padding: '2px 8px',
                            borderRadius: '20px',
                            fontSize: '11px',
                            fontWeight: '600'
                          }}
                        >
                          #{tag}
                        </span>
                      );
                    })}
                  </div>
                ) : (
                  <div />
                )}

                <div style={{ fontSize: '12px', color: '#64748b' }}>
                  📈 clicks: <strong style={{ color: '#cbd5e1' }}>{item.clicks}</strong>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default SemanticSearch;
