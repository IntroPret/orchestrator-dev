import { useMemo, useState, useEffect } from 'react'
import './App.css'

const typeColors = {
  bug: '#91a832',
  dark: '#665345',
  dragon: '#6f59d9',
  electric: '#e4b31b',
  fairy: '#d77baf',
  fighting: '#c85242',
  fire: '#e57546',
  flying: '#8298df',
  ghost: '#7868a9',
  grass: '#67a95b',
  ground: '#c49a58',
  ice: '#66bfc1',
  normal: '#969b9e',
  poison: '#a15aa0',
  psychic: '#dc6280',
  rock: '#aa9259',
  steel: '#75899d',
  water: '#5594dc',
}

function formatName(name) {
  return name
    .split('-')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

function App() {
  const [query, setQuery] = useState('')
  const [typeFilter, setTypeFilter] = useState('all')
  const [favoritesOnly, setFavoritesOnly] = useState(false)
  const [favorites, setFavorites] = useState(() => new Set())
  const [sortOrder, setSortOrder] = useState('number')
  const [pokemonData, setPokemonData] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState('')

  const [chatPrompt, setChatPrompt] = useState('')
  const [chatEntries, setChatEntries] = useState([])
  const [isChatLoading, setIsChatLoading] = useState(false)
  const [chatError, setChatError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    async function loadPokemon() {
      try {
        const response = await fetch('http://localhost:8000/api/pokemon', { 
          signal: controller.signal 
        })

        if(!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`)
        }
        setPokemonData(await response.json())     
      } catch (error) {
        if(!controller.signal.aborted) {
          setLoadError(error instanceof Error ? error.message : 'Could not load Pokémon.')
        }
      } finally {
        if ( !controller.signal.aborted) setIsLoading(false)
      }
    }

    loadPokemon()
    return () => controller.abort()
  }, [])

  const typeOptions = useMemo(
    () => [...new Set(pokemonData.flatMap(({ types }) => types))].sort(),
    [pokemonData],
  )

  const visiblePokemon = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase()
    const filtered = pokemonData.filter((pokemon) => {
      const matchesQuery =
        !normalizedQuery ||
        pokemon.name.includes(normalizedQuery) ||
        String(pokemon.id).includes(normalizedQuery)
      const matchesType = typeFilter === 'all' || pokemon.types.includes(typeFilter)
      const matchesFavorite = !favoritesOnly || favorites.has(pokemon.id)

      return matchesQuery && matchesType && matchesFavorite
    })

    return filtered.sort((a, b) =>
      sortOrder === 'name' ? a.name.localeCompare(b.name) : a.id - b.id,
    )
  }, [pokemonData, favorites, favoritesOnly, query, sortOrder, typeFilter])

  function toggleFavorite(id) {
    setFavorites((currentFavorites) => {
      const nextFavorites = new Set(currentFavorites)
      if (nextFavorites.has(id)) {
        nextFavorites.delete(id)
      } else {
        nextFavorites.add(id)
      }
      return nextFavorites
    })
  }

  function clearFilters() {
    setQuery('')
    setTypeFilter('all')
    setFavoritesOnly(false)
  }

  async function submitChat(event) {
    event.preventDefault()
    const prompt = chatPrompt.trim()
    if (!prompt || isChatLoading) return

    setChatError('')
    setIsChatLoading(true)

    try {
      const response = await fetch('http://localhost:8000/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt }),
      })

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }

      const result = await response.json()
      setChatEntries((entries) => [...entries, { prompt, result }])
      setChatPrompt('')
    } catch (error) {
      setChatError(error instanceof Error ? error.message : 'Could not send message.')
    } finally {
      setIsChatLoading(false)
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="Pokédex home">
          <span className="brand-mark" aria-hidden="true">
            <span />
          </span>
          <span>Pokédex</span>
        </a>
        <nav className="top-nav" aria-label="Main navigation">
          <a className="nav-link active" href="#pokemon">
            Explore
          </a>
          <a className="nav-link" href="#about">
            About
          </a>
        </nav>
        <span className="region-label">
          <span className="region-dot" />
          Kanto region
        </span>
      </header>

      <main>
        <section className="hero" aria-labelledby="page-title">
          <div className="hero-copy">
            <p className="eyebrow">Your field guide to the original 151</p>
            <h1 id="page-title">
              Discover your
              <br />
              next <span>favorite.</span>
            </h1>
            <p className="hero-description">
              Browse the Kanto Pokédex, find a Pokémon, and save the ones you love.
            </p>
            <a className="hero-link" href="#pokemon">
              Explore the Pokédex <span aria-hidden="true">↓</span>
            </a>
          </div>
          <div className="hero-art" aria-hidden="true">
            <div className="hero-orbit orbit-one" />
            <div className="hero-orbit orbit-two" />
            <img src={pokemonData.find((pokemon) => pokemon.id === 25)?.image} alt="" />
            <span className="hero-art-label">#025</span>
          </div>
          <div className="hero-stats" aria-label="Pokédex summary">
            <div>
              <strong>151</strong>
              <span>Pokémon</span>
            </div>
            <div>
              <strong>18</strong>
              <span>Types</span>
            </div>
            <div>
              <strong>{favorites.size.toString().padStart(2, '0')}</strong>
              <span>Favorites</span>
            </div>
          </div>
        </section>

        <section className="assistant-section" aria-labelledby="assistant-title">
          <h2 classname="assistant-title" id="assistant-title">Ask the Pokédex</h2>

          <form className="assistant-form" onSubmit={submitChat}>
            <input
              id="chat-prompt"
              className="assistant-input"
              value={chatPrompt}
              onChange={(event) => setChatPrompt(event.target.value)}
              maxLength={2000}
              placeholder="Compare Pikachu and Charizard..."
            />
            <button className='assistant-submit' type="submit" disabled={isChatLoading || !chatPrompt.trim()}>
              {isChatLoading ? 'Thinking...' : 'Ask'}
            </button>
          </form>

          {chatError && <p className="assistant-error" role="alert">Could not send message: {chatError}</p>}

          {chatEntries.map(({ prompt, result }, index) => (
            <article  className="assistant-entry" key={`${prompt}-${index}`}>
              <p className="assistant-question" ><strong>You:</strong> {prompt}</p>
              <p className="assistant-reply">{result.reply}</p>

              <details className="assistant-steps" open={index === chatEntries.length - 1}  >
                <summary>Orchestrator Steps</summary>
                <ol>
                  {result.steps.map((step, stepIndex) => (
                    <li key={`${step}-${stepIndex}`}>{step}</li>
                  ))}
                </ol>
                <p className="assistant-tokens">
                  Tokens: {result.total_input_tokens} input · {result.total_output_tokens} output
                </p>
              </details>
            </article>
          ))}
        </section>

        <section className="pokedex-section" id="pokemon" aria-labelledby="pokedex-title">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Kanto · National Pokédex</p>
              <h2 id="pokedex-title">Pokédex</h2>
            </div>
            <p className="result-count" aria-live="polite">
              <strong>{visiblePokemon.length}</strong> of 151 entries
            </p>
          </div>

          <div className="toolbar">
            <label className="search-field">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <circle cx="10.8" cy="10.8" r="6.8" />
                <path d="m16 16 4.5 4.5" />
              </svg>
              <span className="visually-hidden">Search Pokémon</span>
              <input
                type="search"
                placeholder="Search by name or number..."
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
              <kbd>/</kbd>
            </label>

            <div className="toolbar-actions">
              <label className="select-field">
                <span className="visually-hidden">Filter by type</span>
                <select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}>
                  <option value="all">All types</option>
                  {typeOptions.map((type) => (
                    <option key={type} value={type}>
                      {formatName(type)}
                    </option>
                  ))}
                </select>
                <span className="select-chevron" aria-hidden="true">
                  ▾
                </span>
              </label>
              <label className="select-field sort-field">
                <span className="visually-hidden">Sort Pokémon</span>
                <select value={sortOrder} onChange={(event) => setSortOrder(event.target.value)}>
                  <option value="number">Number</option>
                  <option value="name">Name</option>
                </select>
                <span className="select-chevron" aria-hidden="true">
                  ▾
                </span>
              </label>
              <button
                className={`favorite-filter${favoritesOnly ? ' selected' : ''}`}
                type="button"
                aria-pressed={favoritesOnly}
                onClick={() => setFavoritesOnly((isActive) => !isActive)}
              >
                <span aria-hidden="true">♡</span>
                Favorites
                {favorites.size > 0 && <span className="favorite-count">{favorites.size}</span>}
              </button>
            </div>
          </div>

          {(query || typeFilter !== 'all' || favoritesOnly) && (
            <div className="active-filters">
              <span>
                {typeFilter !== 'all' ? `${formatName(typeFilter)} Pokémon` : 'Filtered results'}
              </span>
              <button type="button" onClick={clearFilters}>
                Clear filters <span aria-hidden="true">×</span>
              </button>
            </div>
          )}

          {isLoading ? ( 
            <p>Loading Pokémon...</p>
          ) : loadError ? (
            <p role="alert">Could not load Pokémon: {loadError}</p>
          ) : visiblePokemon.length > 0 ? (
            <div className="pokemon-grid">
              {visiblePokemon.map((pokemon) => {
                const isFavorite = favorites.has(pokemon.id)
                const primaryType = pokemon.types[0]

                return (
                  <article
                    className="pokemon-card"
                    key={pokemon.id}
                    style={{ '--type-color': typeColors[primaryType] }}
                  >
                    <div className="card-topline">
                      <span className="pokemon-number">
                        #{String(pokemon.id).padStart(3, '0')}
                      </span>
                      <button
                        className={`favorite-button${isFavorite ? ' favorited' : ''}`}
                        type="button"
                        aria-label={`${isFavorite ? 'Remove' : 'Add'} ${formatName(pokemon.name)} ${
                          isFavorite ? 'from' : 'to'
                        } favorites`}
                        aria-pressed={isFavorite}
                        onClick={() => toggleFavorite(pokemon.id)}
                      >
                        {isFavorite ? '♥' : '♡'}
                      </button>
                    </div>
                    <div className="pokemon-art">
                      <div className="art-glow" />
                      <img
                        src={pokemon.image}
                        alt={formatName(pokemon.name)}
                        loading={pokemon.id > 12 ? 'lazy' : 'eager'}
                      />
                    </div>
                    <div className="card-info">
                      <h3>{formatName(pokemon.name)}</h3>
                      <div className="type-list" aria-label="Types">
                        {pokemon.types.map((type) => (
                          <span className={`type-pill type-${type}`} key={type}>
                            {formatName(type)}
                          </span>
                        ))}
                      </div>
                    </div>
                  </article>
                )
              })}
            </div>
          ) : (
            <div className="empty-state">
              <span aria-hidden="true">⌕</span>
              <h3>No Pokémon found</h3>
              <p>Try another name, number, or type.</p>
              <button type="button" onClick={clearFilters}>
                Clear filters
              </button>
            </div>
          )}
        </section>
      </main>

      <footer className="footer" id="about">
        <span className="footer-brand">Made for curious trainers.</span>
        <span>
          Kanto Pokédex data via{' '}
          <a href="https://pokeapi.co/" target="_blank" rel="noreferrer">
            PokéAPI
          </a>
        </span>
      </footer>
    </div>
  )
}

export default App
