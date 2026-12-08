/**
 * Letterboxd Cinema Analytics - Interactive Application Logic
 */

(function () {
  'use strict';

  // TMDB Image Base URLs
  const TMDB_IMAGE_BASE = 'https://image.tmdb.org/t/p/';
  const POSTER_SIZE_GRID = 'w342';
  const POSTER_SIZE_THUMB = 'w92';
  const BACKDROP_SIZE = 'w1280';

  // Application State
  const state = {
    data: null,
    movies: [],
    filteredMovies: [],
    currentView: 'overview',
    diaryScope: 'overall',
    activeFilter: null, // { type, value, label }
    searchQuery: '',
    sortBy: 'rated_date_desc',
    quickFilter: 'all',
    viewMode: 'grid',
    displayedCount: 36,
    pageSize: 36,
    charts: {},
    chartModes: {
      genre: 'most_watched',
      country: 'most_watched',
      company: 'most_watched',
      language: 'most_watched',
      actors: 'most_watched',
      actresses: 'most_watched',
      director: 'most_watched',
      decades: 'movies',
      years: 'movies',
      topYears: 'most_watched'
    },
    jobPollTimer: null
  };

  // DOM Elements
  const elements = {
    sidebar: document.getElementById('sidebar'),
    mobileMenuToggle: document.getElementById('mobileMenuToggle'),
    navItems: document.querySelectorAll('.nav-item'),
    viewPanes: document.querySelectorAll('.view-pane'),
    viewTitle: document.getElementById('viewTitle'),
    btnJumpExplorer: document.getElementById('btnJumpExplorer'),
    lastUpdatedText: document.getElementById('lastUpdatedText'),
    btnRefreshStats: document.getElementById('btnRefreshStats'),
    btnUpdateDB: document.getElementById('btnUpdateDB'),
    jobStatusBanner: document.getElementById('jobStatusBanner'),
    jobStatusText: document.getElementById('jobStatusText'),
    
    // Filter ribbon
    activeFilterRibbon: document.getElementById('activeFilterRibbon'),
    filterDescriptionText: document.getElementById('filterDescriptionText'),
    filterCountPill: document.getElementById('filterCountPill'),
    btnClearFilter: document.getElementById('btnClearFilter'),
    btnViewFiltered: document.getElementById('btnViewFiltered'),

    // Overview Summary (No emojis, Name / Value)
    kpiMoviesWatched: document.getElementById('kpiMoviesWatched'),
    kpiMyAvgRating: document.getElementById('kpiMyAvgRating'),
    kpiImdbDiff: document.getElementById('kpiImdbDiff'),
    kpiWatchTime: document.getElementById('kpiWatchTime'),
    kpiTopGenre: document.getElementById('kpiTopGenre'),
    kpiReleaseSpan: document.getElementById('kpiReleaseSpan'),

    // Diary Section
    diarySubTabs: document.getElementById('diarySubTabs'),
    diaryKpiEntries: document.getElementById('diaryKpiEntries'),
    diaryKpiUniqueMovies: document.getElementById('diaryKpiUniqueMovies'),
    diaryKpiReviews: document.getElementById('diaryKpiReviews'),
    diaryKpiRewatches: document.getElementById('diaryKpiRewatches'),
    diaryKpiAvgRating: document.getElementById('diaryKpiAvgRating'),
    diaryKpiWatchTime: document.getElementById('diaryKpiWatchTime'),
    diaryRatingSubtitle: document.getElementById('diaryRatingSubtitle'),
    diaryDateRangeTag: document.getElementById('diaryDateRangeTag'),
    diaryMilestoneProgress: document.getElementById('diaryMilestoneProgress'),
    diaryMilestonesList: document.getElementById('diaryMilestonesList'),
    diaryMostWatchedList: document.getElementById('diaryMostWatchedList'),

    // Quick jump boxes
    quickFiveStarsCard: document.getElementById('quickFiveStarsCard'),
    quickFourPlusCard: document.getElementById('quickFourPlusCard'),
    quickCollectionsCard: document.getElementById('quickCollectionsCard'),
    quickDivergenceCard: document.getElementById('quickDivergenceCard'),
    quickFiveStarCount: document.getElementById('quickFiveStarCount'),
    quickFourPlusCount: document.getElementById('quickFourPlusCount'),
    quickCollectionsCount: document.getElementById('quickCollectionsCount'),
    quickDivergenceCount: document.getElementById('quickDivergenceCount'),

    // Lists
    youLovedMoreList: document.getElementById('youLovedMoreList'),
    imdbLovedMoreList: document.getElementById('imdbLovedMoreList'),
    collectionsGrid: document.getElementById('collectionsGrid'),

    // Explorer controls
    searchInput: document.getElementById('searchInput'),
    btnClearSearch: document.getElementById('btnClearSearch'),
    sortSelect: document.getElementById('sortSelect'),
    btnViewGrid: document.getElementById('btnViewGrid'),
    btnViewTable: document.getElementById('btnViewTable'),
    quickFilterPills: document.getElementById('quickFilterPills'),
    resultCountBadge: document.getElementById('resultCountBadge'),
    moviesContainer: document.getElementById('moviesContainer'),
    btnLoadMore: document.getElementById('btnLoadMore'),

    // Modal
    movieModal: document.getElementById('movieModal'),
    modalCloseBtn: document.getElementById('modalCloseBtn'),
    modalBanner: document.getElementById('modalBanner'),
    modalPoster: document.getElementById('modalPoster'),
    modalTitle: document.getElementById('modalTitle'),
    modalYear: document.getElementById('modalYear'),
    modalRuntime: document.getElementById('modalRuntime'),
    modalLanguage: document.getElementById('modalLanguage'),
    modalLiked: document.getElementById('modalLiked'),
    modalCollection: document.getElementById('modalCollection'),
    modalUserRating: document.getElementById('modalUserRating'),
    modalRatedDate: document.getElementById('modalRatedDate'),
    modalImdbRating: document.getElementById('modalImdbRating'),
    modalImdbVotes: document.getElementById('modalImdbVotes'),
    modalDiffSummary: document.getElementById('modalDiffSummary'),
    modalDirectors: document.getElementById('modalDirectors'),
    modalCast: document.getElementById('modalCast'),
    modalGenres: document.getElementById('modalGenres'),
    modalCountries: document.getElementById('modalCountries'),
    modalCompanies: document.getElementById('modalCompanies'),
    modalReleaseDate: document.getElementById('modalReleaseDate'),
    modalLetterboxdLink: document.getElementById('modalLetterboxdLink'),
    modalImdbLink: document.getElementById('modalImdbLink')
  };

  // Chart Styling Palette (Modern Theme)
  const chartPalette = {
    green: '#6366f1',
    greenAlpha: 'rgba(99, 102, 241, 0.75)',
    orange: '#8b5cf6',
    blue: '#06b6d4',
    purple: '#a855f7',
    red: '#f43f5e',
    yellow: '#f59e0b',
    grid: 'rgba(255, 255, 255, 0.06)',
    text: '#a1a1aa',
    ratingGradient: [
      '#f43f5e', '#fb7185', '#f59e0b', '#fbbf24', '#14b8a6',
      '#10b981', '#06b6d4', '#38bdf8', '#6366f1', '#8b5cf6'
    ],
    pieColors: [
      '#6366f1', '#06b6d4', '#8b5cf6', '#10b981', '#f59e0b',
      '#f43f5e', '#38bdf8', '#a855f7', '#14b8a6', '#ec4899',
      '#3b82f6', '#64748b'
    ]
  };

  // Helper: Format rating into Letterboxd stars
  function formatStars(rating) {
    if (rating === null || rating === undefined) return 'Unrated';
    const full = Math.floor(rating);
    const half = rating % 1 !== 0;
    return '★'.repeat(full) + (half ? '½' : '');
  }

  function getPosterUrl(path, size = POSTER_SIZE_GRID) {
    if (!path) return null;
    return `${TMDB_IMAGE_BASE}${size}${path}`;
  }

  function getBackdropUrl(path) {
    if (!path) return null;
    return `${TMDB_IMAGE_BASE}${BACKDROP_SIZE}${path}`;
  }

  // --- Initializer ---
  async function init() {
    setupEventListeners();

    // 1. Preloaded data from data.js
    if (window.LETTERBOXD_DATA) {
      loadData(window.LETTERBOXD_DATA);
    }

    // 2. Dynamic fetch if running through web server
    if (window.location.protocol.startsWith('http')) {
      try {
        const res = await fetch('/api/stats');
        if (res.ok) {
          const freshData = await res.json();
          loadData(freshData);
        }
      } catch (err) {
        console.log('Using static preloaded data', err);
      }
    }
  }

  function loadData(data) {
    state.data = data;
    state.movies = data.movies || [];

    try { renderOverviewSummary(data.kpi, data); } catch (e) { console.error('Error rendering Overview:', e); }
    try { renderDiarySection(data.diary); } catch (e) { console.error('Error rendering Diary:', e); }
    try { renderRatingsChart(data.rating_distribution); } catch (e) { console.error('Error rendering Ratings Chart:', e); }
    try { renderTimelineCharts(data.year_decade_distribution); } catch (e) { console.error('Error rendering Timeline Charts:', e); }
    try { renderGenresCharts(data.genres); } catch (e) { console.error('Error rendering Genres Charts:', e); }
    try { renderWorldCharts(data.countries, data.languages); } catch (e) { console.error('Error rendering World Charts:', e); }
    try { renderCastCharts(data.cast, data.directors); } catch (e) { console.error('Error rendering Cast Charts:', e); }
    try { renderCompaniesChart(data.companies); } catch (e) { console.error('Error rendering Companies Chart:', e); }
    try { renderCollections(data.collections); } catch (e) { console.error('Error rendering Collections:', e); }
    try { renderTasteDivergence(data.rating_differences); } catch (e) { console.error('Error rendering Taste Divergence:', e); }
    try { renderScatterDiffChart(data.movies); } catch (e) { console.error('Error rendering Scatter Chart:', e); }
    try { applyFilterAndRender(); } catch (e) { console.error('Error rendering Movies Explorer:', e); }
  }

  // --- View Switcher ---
  const viewTitles = {
    overview: 'Overview',
    diary: 'Cinema Diary',
    timeline: 'Release Timeline',
    genres: 'Genres Breakdown',
    world: 'Country & Language',
    cast: 'Cast & Directors',
    companies: 'Production Companies & Studios',
    collections: 'Franchises & Sagas',
    taste: 'Taste Divergence (You vs. IMDb)',
    explorer: 'Film Explorer'
  };

  function switchView(viewName) {
    state.currentView = viewName;
    elements.viewTitle.textContent = viewTitles[viewName] || 'Cinema Analytics';

    // Update Nav
    elements.navItems.forEach(item => {
      if (item.dataset.view === viewName) {
        item.classList.add('active');
      } else {
        item.classList.remove('active');
      }
    });

    // Update Panes
    elements.viewPanes.forEach(pane => {
      if (pane.id === `view-${viewName}`) {
        pane.classList.add('active');
      } else {
        pane.classList.remove('active');
      }
    });

    // Close mobile sidebar
    elements.sidebar.classList.remove('open');

    // Trigger chart resize for the newly visible view
    setTimeout(() => {
      Object.values(state.charts).forEach(chart => {
        if (chart) {
          if (typeof chart.resize === 'function') chart.resize();
          if (typeof chart.update === 'function') chart.update();
        }
      });
    }, 50);

    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  // --- 1. OVERVIEW SUMMARY (No emojis, Name / Value format) ---
  function renderOverviewSummary(kpi, data) {
    if (!kpi) return;

    elements.lastUpdatedText.textContent = `Updated: ${kpi.last_updated || 'Just now'}`;

    // 1. Movies watched / 441
    elements.kpiMoviesWatched.textContent = kpi.total_movies.toLocaleString();

    // 2. My average rating / 2.92★
    elements.kpiMyAvgRating.textContent = `${kpi.avg_rating.toFixed(2)}★`;

    // 3. Difference with IMDb / -0.44★
    const diffVal = kpi.imdb_diff !== undefined ? kpi.imdb_diff : (kpi.avg_rating - kpi.avg_imdb_rating).toFixed(2);
    const sign = diffVal > 0 ? '+' : '';
    elements.kpiImdbDiff.textContent = `${sign}${Number(diffVal).toFixed(2)}★`;
    elements.kpiImdbDiff.className = `summary-value ${diffVal >= 0 ? 'highlight-green' : 'highlight-blue'}`;

    // 4. Watch time / 37 days 14 hours
    elements.kpiWatchTime.textContent = kpi.watch_time_days_hours || `${kpi.total_runtime_days} days`;

    // 5. Top genre / Action (210)
    const topGName = kpi.top_genre_name || (data.genres?.most_watched?.[0]?.name ?? '-');
    const topGCnt = kpi.top_genre_count || (data.genres?.most_watched?.[0]?.count ?? '');
    elements.kpiTopGenre.textContent = topGCnt ? `${topGName} (${topGCnt})` : topGName;

    // 6. Release span / 1976 – 2026
    elements.kpiReleaseSpan.textContent = `${kpi.min_year} – ${kpi.max_year}`;

    // Quick Highlights Counts
    const fiveStars = state.movies.filter(m => m.rating === 5.0).length;
    const fourPlus = state.movies.filter(m => m.rating >= 4.0).length;
    const collsCount = (data.collections || []).length;
    const divCount = state.movies.filter(m => m.diff !== null && Math.abs(m.diff) >= 1.0).length;

    elements.quickFiveStarCount.textContent = fiveStars;
    elements.quickFourPlusCount.textContent = fourPlus;
    elements.quickCollectionsCount.textContent = collsCount;
    elements.quickDivergenceCount.textContent = divCount;
  }

  // --- Chart Helper Generator ---
  function makeChartOptions(onClickHandler, isHorizontal = false) {
    return {
      responsive: true,
      maintainAspectRatio: false,
      onClick: (event, activeElements) => {
        if (activeElements && activeElements.length > 0 && onClickHandler) {
          const index = activeElements[0].index;
          onClickHandler(index);
        }
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: 'rgba(13, 15, 22, 0.96)',
          titleColor: '#f4f4f5',
          bodyColor: '#38bdf8',
          borderColor: 'rgba(99, 102, 241, 0.45)',
          borderWidth: 1,
          padding: 10,
          displayColors: false,
          callbacks: {}
        }
      },
      scales: {
        x: {
          grid: { color: chartPalette.grid, drawBorder: false },
          ticks: { color: chartPalette.text, font: { family: 'Plus Jakarta Sans', size: 11 } }
        },
        y: {
          grid: { color: chartPalette.grid, drawBorder: false },
          ticks: { color: chartPalette.text, font: { family: 'Plus Jakarta Sans', size: 11 } }
        }
      }
    };
  }

  // --- 1. Overview: Rating Distribution ---
  function renderRatingsChart(dist) {
    const canvas = document.getElementById('ratingsChart');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (state.charts.ratings) state.charts.ratings.destroy();

    const labels = dist.map(d => d.label);
    const counts = dist.map(d => d.count);

    state.charts.ratings = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [{
          data: counts,
          backgroundColor: chartPalette.ratingGradient,
          borderRadius: 6,
          hoverBorderColor: '#ffffff',
          hoverBorderWidth: 2
        }]
      },
      options: makeChartOptions((idx) => {
        const item = dist[idx];
        setFilter('rating', item.rating, `Rating: ${item.label} (${item.stars})`);
      })
    });
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  // --- 1b. Diary Section (Overall & Per-Year) ---
  function renderDiarySection(diaryData) {
    if (!diaryData || !elements.diarySubTabs) return;

    const years = diaryData.years || [];
    const scopes = ['overall', ...years];
    if (!scopes.includes(state.diaryScope)) {
      state.diaryScope = 'overall';
    }

    elements.diarySubTabs.innerHTML = '';
    scopes.forEach(scope => {
      const btn = document.createElement('button');
      btn.className = `toggle-btn${state.diaryScope === scope ? ' active' : ''}`;
      btn.dataset.scope = scope;
      btn.textContent = scope === 'overall' ? 'Overall' : scope;
      btn.addEventListener('click', () => {
        state.diaryScope = scope;
        elements.diarySubTabs.querySelectorAll('.toggle-btn').forEach(b => {
          b.classList.toggle('active', b.dataset.scope === scope);
        });
        renderDiaryScope(diaryData, scope);
      });
      elements.diarySubTabs.appendChild(btn);
    });

    renderDiaryScope(diaryData, state.diaryScope);
  }

  function _findMovieForDiaryItem(movieId) {
    return state.movies.find(m => m.movie_id === movieId || m.id === movieId) || null;
  }

  function renderDiaryScope(diaryData, scope) {
    const scopeData = scope === 'overall'
      ? diaryData.overall
      : (diaryData.by_year ? diaryData.by_year[scope] : null);
    if (!scopeData) return;

    const kpi = scopeData.kpi || {};
    elements.diaryKpiEntries.textContent = (kpi.total_entries || 0).toLocaleString();
    elements.diaryKpiUniqueMovies.textContent = (kpi.unique_movies || 0).toLocaleString();
    elements.diaryKpiReviews.textContent = (kpi.total_reviews || 0).toLocaleString();
    elements.diaryKpiRewatches.textContent = (kpi.total_rewatches || 0).toLocaleString();
    elements.diaryKpiAvgRating.textContent = kpi.avg_rating ? `${Number(kpi.avg_rating).toFixed(2)}★` : '-';
    elements.diaryKpiWatchTime.textContent = kpi.watch_time_days_hours || '-';

    if (elements.diaryRatingSubtitle) {
      elements.diaryRatingSubtitle.textContent = scope === 'overall'
        ? 'Rating breakdown across all diary entries'
        : `Rating breakdown for ${scope} diary entries`;
    }
    if (elements.diaryDateRangeTag) {
      elements.diaryDateRangeTag.textContent = (kpi.first_entry_date && kpi.last_entry_date)
        ? `${kpi.first_entry_date} to ${kpi.last_entry_date}`
        : 'No entries';
    }

    // Diary Rating Distribution Chart
    const canvas = document.getElementById('diaryRatingsChart');
    if (canvas) {
      const ctx = canvas.getContext('2d');
      if (state.charts.diaryRatings) state.charts.diaryRatings.destroy();
      const dist = scopeData.rating_distribution || [];
      state.charts.diaryRatings = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: dist.map(d => d.label),
          datasets: [{
            data: dist.map(d => d.count),
            backgroundColor: chartPalette.ratingGradient,
            borderRadius: 6,
            hoverBorderColor: '#ffffff',
            hoverBorderWidth: 2
          }]
        },
        options: makeChartOptions()
      });
    }

    // Milestone Progress Bar
    const nextM = scopeData.next_milestone;
    if (elements.diaryMilestoneProgress) {
      if (nextM && nextM.target) {
        const pct = Math.min(100, Math.round((nextM.current / nextM.target) * 100));
        elements.diaryMilestoneProgress.innerHTML = `
          <div class="milestone-progress-header">
            <span>Next milestone: <strong>${nextM.label}</strong></span>
            <span>${nextM.current} / ${nextM.target} (${nextM.remaining} to go)</span>
          </div>
          <div class="milestone-progress-bar">
            <div class="milestone-progress-fill" style="width: ${pct}%"></div>
          </div>
        `;
      } else {
        elements.diaryMilestoneProgress.innerHTML = '';
      }
    }

    // Milestones List
    const milestones = scopeData.milestones || [];
    elements.diaryMilestonesList.innerHTML = '';
    if (milestones.length === 0) {
      elements.diaryMilestonesList.innerHTML = '<div class="diary-empty-state">No diary milestones recorded yet.</div>';
    } else {
      milestones.forEach(item => {
        const row = document.createElement('div');
        row.className = 'diary-row';
        const posterUrl = getPosterUrl(item.poster_path, POSTER_SIZE_THUMB);
        const starsStr = item.rating ? formatStars(item.rating) : 'Unrated';
        const badges = [
          `<span class="diary-badge milestone">${item.label}</span>`,
          item.rewatch ? '<span class="diary-badge rewatch">Rewatch</span>' : '',
          item.review ? '<span class="diary-badge review">Reviewed</span>' : ''
        ].filter(Boolean).join('');

        row.innerHTML = `
          ${posterUrl ? `<img class="diary-poster-thumb" src="${posterUrl}" alt="${escapeHtml(item.name)}" loading="lazy">` : '<div class="diary-poster-thumb"></div>'}
          <div class="diary-row-main">
            <div class="diary-row-title-line">
              <span class="diary-row-title">${escapeHtml(item.name)}</span>
              <span class="diary-row-year">(${item.year || '-'})</span>
              ${badges}
            </div>
            <div class="diary-row-meta">
              <span>Watched ${item.watched_date}</span>
              <span>&bull;</span>
              <span>${starsStr}</span>
            </div>
          </div>
        `;
        row.addEventListener('click', () => {
          const movieObj = _findMovieForDiaryItem(item.movie_id);
          if (movieObj) openModal(movieObj);
        });
        elements.diaryMilestonesList.appendChild(row);
      });
    }

    // Most Watched List
    const mostWatched = scopeData.most_watched || [];
    elements.diaryMostWatchedList.innerHTML = '';
    if (mostWatched.length === 0) {
      elements.diaryMostWatchedList.innerHTML = '<div class="diary-empty-state">No movies watched multiple times in this period.</div>';
    } else {
      mostWatched.forEach(item => {
        const row = document.createElement('div');
        row.className = 'diary-row';
        const posterUrl = getPosterUrl(item.poster_path, POSTER_SIZE_THUMB);
        const avgStr = item.avg_rating ? `${Number(item.avg_rating).toFixed(1)}★ avg` : 'Unrated';

        row.innerHTML = `
          ${posterUrl ? `<img class="diary-poster-thumb" src="${posterUrl}" alt="${escapeHtml(item.name)}" loading="lazy">` : '<div class="diary-poster-thumb"></div>'}
          <div class="diary-row-main">
            <div class="diary-row-title-line">
              <span class="diary-row-title">${escapeHtml(item.name)}</span>
              <span class="diary-row-year">(${item.year || '-'})</span>
              <span class="diary-badge watch-count">${item.watch_count}x watched</span>
            </div>
            <div class="diary-row-meta">
              <span>${avgStr}</span>
              <span>&bull;</span>
              <span>Latest: ${item.latest_watched_date}</span>
            </div>
          </div>
        `;
        row.addEventListener('click', () => {
          const movieObj = _findMovieForDiaryItem(item.movie_id);
          if (movieObj) openModal(movieObj);
        });
        elements.diaryMostWatchedList.appendChild(row);
      });
    }
  }

  // --- 2. Timeline: Decades, Years & Top Years Charts ---
  function renderTimelineCharts(dist) {
    if (!dist) return;
    const decades = dist.decades || [];
    const years = dist.years || [];

    // Decades Chart
    const canvasDecades = document.getElementById('decadesChart');
    if (canvasDecades) {
      const ctx = canvasDecades.getContext('2d');
      if (state.charts.decades) state.charts.decades.destroy();

      const isMovies = state.chartModes.decades === 'movies';
      const dataVals = decades.map(d => isMovies ? d.count : (d.avg_rating || 0));
      const opts = makeChartOptions((idx) => {
        const item = decades[idx];
        if (item) setFilter('decade', item.decade, `Decade: ${item.label}`);
      });
      opts.plugins.tooltip.callbacks = {
        label: (ctx) => {
          const item = decades[ctx.dataIndex];
          if (!item) return '';
          return isMovies
            ? `${item.count} films (avg ${item.avg_rating}★)`
            : `Avg: ${item.avg_rating}★ (${item.count} films)`;
        }
      };
      if (!isMovies) {
        opts.scales.y.min = 0;
        opts.scales.y.max = 5;
        opts.scales.y.ticks = { ...opts.scales.y.ticks, stepSize: 0.5, callback: (v) => v + '★' };
      }

      state.charts.decades = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: decades.map(d => d.label),
          datasets: [{
            data: dataVals,
            backgroundColor: isMovies ? 'rgba(6, 182, 212, 0.78)' : 'rgba(139, 92, 246, 0.78)',
            hoverBackgroundColor: isMovies ? chartPalette.blue : chartPalette.orange,
            borderRadius: 6
          }]
        },
        options: opts
      });
    }

    // Years Chart
    const canvasYears = document.getElementById('yearsChart');
    if (canvasYears) {
      const ctx = canvasYears.getContext('2d');
      if (state.charts.years) state.charts.years.destroy();

      const isMovies = state.chartModes.years === 'movies';
      const dataVals = years.map(d => isMovies ? d.count : (d.avg_rating || 0));
      const opts = makeChartOptions((idx) => {
        const item = years[idx];
        if (item) setFilter('year', item.year, `Release Year: ${item.label}`);
      });
      opts.plugins.tooltip.callbacks = {
        label: (ctx) => {
          const item = years[ctx.dataIndex];
          if (!item) return '';
          return isMovies
            ? `${item.count} films (avg ${item.avg_rating}★)`
            : `Avg: ${item.avg_rating}★ (${item.count} films)`;
        }
      };
      if (!isMovies) {
        opts.scales.y.min = 0;
        opts.scales.y.max = 5;
        opts.scales.y.ticks = { ...opts.scales.y.ticks, stepSize: 0.5, callback: (v) => v + '★' };
      }

      state.charts.years = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: years.map(d => d.label),
          datasets: [{
            data: dataVals,
            backgroundColor: isMovies ? 'rgba(99, 102, 241, 0.78)' : 'rgba(168, 85, 247, 0.75)',
            hoverBackgroundColor: isMovies ? chartPalette.green : chartPalette.purple,
            borderRadius: 3
          }]
        },
        options: opts
      });
    }

    // Top Years Chart (Most Watched / Highest Rated)
    const canvasTopYears = document.getElementById('topYearsChart');
    if (canvasTopYears) {
      const ctx = canvasTopYears.getContext('2d');
      if (state.charts.topYears) state.charts.topYears.destroy();

      const isMostWatched = state.chartModes.topYears === 'most_watched';
      const MIN_COUNT_FOR_RATING = 3;

      const items = isMostWatched
        ? [...years].sort((a, b) => b.count - a.count || b.avg_rating - a.avg_rating).slice(0, 15)
        : [...years]
            .filter(y => y.count >= MIN_COUNT_FOR_RATING && y.avg_rating > 0)
            .sort((a, b) => b.avg_rating - a.avg_rating || b.count - a.count)
            .slice(0, 15);

      const opts = makeChartOptions((idx) => {
        const item = items[idx];
        if (item) setFilter('year', item.year, `Release Year: ${item.label}`);
      }, true);
      opts.indexAxis = 'y';
      opts.plugins.tooltip.callbacks = {
        label: (ctx) => {
          const item = items[ctx.dataIndex];
          if (!item) return '';
          return isMostWatched
            ? `${item.count} films (avg ${item.avg_rating}★)`
            : `Avg: ${item.avg_rating}★ (${item.count} films)`;
        }
      };
      if (!isMostWatched) {
        opts.scales.x = {
          ...opts.scales.x,
          min: 0,
          max: 5,
          ticks: { ...opts.scales.x.ticks, stepSize: 0.5, callback: (v) => v + '★' }
        };
      }

      state.charts.topYears = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: items.map(d => d.label),
          datasets: [{
            data: items.map(d => isMostWatched ? d.count : d.avg_rating),
            backgroundColor: isMostWatched ? 'rgba(6, 182, 212, 0.78)' : 'rgba(99, 102, 241, 0.78)',
            hoverBackgroundColor: isMostWatched ? chartPalette.blue : chartPalette.green,
            borderRadius: 4
          }]
        },
        options: opts
      });
    }
  }

  // --- 3. Genres: Ranking Bar Chart ---
  function renderGenresCharts(genresData) {
    if (!genresData) return;

    const canvasBar = document.getElementById('genresBarChart');
    if (canvasBar) {
      const ctx = canvasBar.getContext('2d');
      if (state.charts.genresBar) state.charts.genresBar.destroy();

      const isMostWatched = state.chartModes.genre === 'most_watched';
      const items = ((isMostWatched ? genresData.most_watched : genresData.highest_rated) || []).slice(0, 10);
      const labels = items.map(d => d.name);
      const dataVals = items.map(d => isMostWatched ? d.count : d.avg_rating);

      const opts = makeChartOptions((idx) => {
        const item = items[idx];
        if (item) setFilter('genre', item.name, `Genre: ${item.name}`);
      }, true);
      opts.indexAxis = 'y';
      opts.plugins.tooltip.callbacks = {
        label: (ctx) => {
          const item = items[ctx.dataIndex];
          if (!item) return '';
          return isMostWatched ? `${item.count} films (avg ${item.avg_rating}★)` : `Avg: ${item.avg_rating}★ (${item.count} films)`;
        }
      };

      state.charts.genresBar = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: labels,
          datasets: [{
            data: dataVals,
            backgroundColor: 'rgba(139, 92, 246, 0.78)',
            hoverBackgroundColor: chartPalette.orange,
            borderRadius: 4
          }]
        },
        options: opts
      });
    }
  }

  // --- 4. World: Countries & Languages Charts ---
  function renderWorldCharts(countryData, langData) {
    // Countries Chart
    const canvasCountry = document.getElementById('countriesChart');
    if (canvasCountry && countryData) {
      const ctx = canvasCountry.getContext('2d');
      if (state.charts.countries) state.charts.countries.destroy();

      const isMostWatched = state.chartModes.country === 'most_watched';
      const items = ((isMostWatched ? countryData.most_watched : countryData.highest_rated) || []).slice(0, 10);
      const labels = items.map(d => d.name || d.code);
      const dataVals = items.map(d => isMostWatched ? d.count : d.avg_rating);

      const opts = makeChartOptions((idx) => {
        const item = items[idx];
        if (item) setFilter('country', item.name || item.code, `Country: ${item.name || item.code}`);
      }, true);
      opts.indexAxis = 'y';
      opts.plugins.tooltip.callbacks = {
        label: (ctx) => {
          const item = items[ctx.dataIndex];
          if (!item) return '';
          return isMostWatched ? `${item.count} films (avg ${item.avg_rating}★)` : `Avg: ${item.avg_rating}★ (${item.count} films)`;
        }
      };

      state.charts.countries = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: labels,
          datasets: [{
            data: dataVals,
            backgroundColor: 'rgba(235, 77, 75, 0.75)',
            hoverBackgroundColor: chartPalette.red,
            borderRadius: 4
          }]
        },
        options: opts
      });
    }

    // Languages Chart
    const canvasLang = document.getElementById('languagesChart');
    if (canvasLang && langData) {
      const ctx = canvasLang.getContext('2d');
      if (state.charts.languages) state.charts.languages.destroy();

      const isMostWatched = state.chartModes.language === 'most_watched';
      const items = ((isMostWatched ? langData.most_watched : langData.highest_rated) || []).slice(0, 10);
      const labels = items.map(d => d.name || d.code);
      const dataVals = items.map(d => isMostWatched ? d.count : d.avg_rating);

      const opts = makeChartOptions((idx) => {
        const item = items[idx];
        if (item) setFilter('language', item.name || item.code, `Language: ${item.name || item.code}`);
      }, true);
      opts.indexAxis = 'y';
      opts.plugins.tooltip.callbacks = {
        label: (ctx) => {
          const item = items[ctx.dataIndex];
          if (!item) return '';
          return isMostWatched ? `${item.count} films (avg ${item.avg_rating}★)` : `Avg: ${item.avg_rating}★ (${item.count} films)`;
        }
      };

      state.charts.languages = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: labels,
          datasets: [{
            data: dataVals,
            backgroundColor: 'rgba(6, 182, 212, 0.78)',
            hoverBackgroundColor: chartPalette.blue,
            borderRadius: 4
          }]
        },
        options: opts
      });
    }
  }

  // --- 5. Cast & Directors: Actors, Actresses, Directors ---
  function renderCastCharts(castData, dirData) {
    // 1. Actors (Male - gender index 2)
    const canvasActors = document.getElementById('actorsChart');
    if (canvasActors && castData && castData.actors) {
      const ctx = canvasActors.getContext('2d');
      if (state.charts.actors) state.charts.actors.destroy();

      const isMostWatched = state.chartModes.actors === 'most_watched';
      const items = ((isMostWatched ? castData.actors.most_watched : castData.actors.highest_rated) || []).slice(0, 10);
      const labels = items.map(d => d.name);
      const dataVals = items.map(d => isMostWatched ? d.count : d.avg_rating);

      const opts = makeChartOptions((idx) => {
        const item = items[idx];
        if (item) setFilter('actor', item.name, `Actor: ${item.name}`);
      }, true);
      opts.indexAxis = 'y';
      opts.plugins.tooltip.callbacks = {
        label: (ctx) => {
          const item = items[ctx.dataIndex];
          if (!item) return '';
          return isMostWatched ? `${item.count} films (avg ${item.avg_rating}★)` : `Avg: ${item.avg_rating}★ (${item.count} films)`;
        }
      };

      state.charts.actors = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: labels,
          datasets: [{
            data: dataVals,
            backgroundColor: 'rgba(168, 85, 247, 0.75)',
            hoverBackgroundColor: chartPalette.purple,
            borderRadius: 4
          }]
        },
        options: opts
      });
    }

    // 2. Actresses (Female - gender index 1)
    const canvasActresses = document.getElementById('actressesChart');
    if (canvasActresses && castData && castData.actresses) {
      const ctx = canvasActresses.getContext('2d');
      if (state.charts.actresses) state.charts.actresses.destroy();

      const isMostWatched = state.chartModes.actresses === 'most_watched';
      const items = ((isMostWatched ? castData.actresses.most_watched : castData.actresses.highest_rated) || []).slice(0, 10);
      const labels = items.map(d => d.name);
      const dataVals = items.map(d => isMostWatched ? d.count : d.avg_rating);

      const opts = makeChartOptions((idx) => {
        const item = items[idx];
        if (item) setFilter('actor', item.name, `Actress: ${item.name}`);
      }, true);
      opts.indexAxis = 'y';
      opts.plugins.tooltip.callbacks = {
        label: (ctx) => {
          const item = items[ctx.dataIndex];
          if (!item) return '';
          return isMostWatched ? `${item.count} films (avg ${item.avg_rating}★)` : `Avg: ${item.avg_rating}★ (${item.count} films)`;
        }
      };

      state.charts.actresses = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: labels,
          datasets: [{
            data: dataVals,
            backgroundColor: 'rgba(255, 107, 129, 0.75)',
            hoverBackgroundColor: '#ff6b81',
            borderRadius: 4
          }]
        },
        options: opts
      });
    }

    // 3. Directors (No gender separation)
    const canvasDirs = document.getElementById('directorsChart');
    if (canvasDirs && dirData) {
      const ctx = canvasDirs.getContext('2d');
      if (state.charts.directors) state.charts.directors.destroy();

      const isMostWatched = state.chartModes.director === 'most_watched';
      const items = ((isMostWatched ? dirData.most_watched : dirData.highest_rated) || []).slice(0, 10);
      const labels = items.map(d => d.name);
      const dataVals = items.map(d => isMostWatched ? d.count : d.avg_rating);

      const opts = makeChartOptions((idx) => {
        const item = items[idx];
        if (item) setFilter('director', item.name, `Director: ${item.name}`);
      }, true);
      opts.indexAxis = 'y';
      opts.plugins.tooltip.callbacks = {
        label: (ctx) => {
          const item = items[ctx.dataIndex];
          if (!item) return '';
          return isMostWatched ? `${item.count} films (avg ${item.avg_rating}★)` : `Avg: ${item.avg_rating}★ (${item.count} films)`;
        }
      };

      state.charts.directors = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: labels,
          datasets: [{
            data: dataVals,
            backgroundColor: 'rgba(99, 102, 241, 0.78)',
            hoverBackgroundColor: chartPalette.green,
            borderRadius: 4
          }]
        },
        options: opts
      });
    }
  }

  // --- Production Companies & Studios Chart ---
  function renderCompaniesChart(companyData) {
    const canvas = document.getElementById('companiesChart');
    if (!canvas || !companyData) return;
    const ctx = canvas.getContext('2d');
    if (state.charts.companies) state.charts.companies.destroy();

    const isMostWatched = state.chartModes.company === 'most_watched';
    const items = ((isMostWatched ? companyData.most_watched : companyData.highest_rated) || []).slice(0, 15);
    const labels = items.map(d => d.name);
    const dataVals = items.map(d => isMostWatched ? d.count : d.avg_rating);

    const opts = makeChartOptions((idx) => {
      const item = items[idx];
      if (item) setFilter('company', item.name, `Studio: ${item.name}`);
    }, true);
    opts.indexAxis = 'y';
    opts.plugins.tooltip.callbacks = {
      label: (ctx) => {
        const item = items[ctx.dataIndex];
        if (!item) return '';
        return isMostWatched 
          ? `${item.count} films (avg ${item.avg_rating}★)` 
          : `Avg: ${item.avg_rating}★ (${item.count} films)`;
      }
    };

    state.charts.companies = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [{
          data: dataVals,
          backgroundColor: 'rgba(139, 92, 246, 0.78)',
          hoverBackgroundColor: chartPalette.orange,
          borderRadius: 4
        }]
      },
      options: opts
    });
  }

  // --- 6. Collections Section ---
  function createCollectionCard(col) {
    const card = document.createElement('div');
    card.className = 'collection-card';
    const posterUrl = getPosterUrl(col.poster_path, POSTER_SIZE_THUMB);

    card.innerHTML = `
      ${posterUrl ? `<img src="${posterUrl}" class="collection-poster" alt="${col.name}" loading="lazy">` : `<div class="collection-poster"></div>`}
      <div class="collection-info">
        <div class="collection-name" title="${col.name}">${col.name}</div>
        <div class="collection-progress-wrap">
          <div class="progress-labels">
            <span>${col.watched_count} / ${col.total_movies} watched</span>
            <span><strong>${col.percent}%</strong></span>
          </div>
          <div class="progress-bar-bg">
            <div class="progress-bar-fill ${col.percent === 100 ? 'complete' : ''}" style="width: ${col.percent}%"></div>
          </div>
        </div>
      </div>
    `;

    card.addEventListener('click', () => {
      setFilter('collection', col.id, `Franchise: ${col.name}`);
    });

    return card;
  }

  function renderCollections(collections) {
    elements.collectionsGrid.innerHTML = '';
    if (!collections || collections.length === 0) return;

    const completed = collections.filter(c => c.percent === 100);
    const incomplete = collections.filter(c => c.percent < 100);

    if (completed.length > 0) {
      const section = document.createElement('div');
      section.className = 'collections-section-block';
      section.innerHTML = `
        <h3 class="collections-section-title">
          Completed Collections
          <span class="collections-section-count">${completed.length}</span>
        </h3>
        <div class="collections-grid"></div>
      `;
      const grid = section.querySelector('.collections-grid');
      completed.forEach(col => grid.appendChild(createCollectionCard(col)));
      elements.collectionsGrid.appendChild(section);
    }

    if (incomplete.length > 0) {
      const section = document.createElement('div');
      section.className = 'collections-section-block';
      section.innerHTML = `
        <h3 class="collections-section-title">
          In Progress
          <span class="collections-section-count incomplete">${incomplete.length}</span>
        </h3>
        <div class="collections-grid"></div>
      `;
      const grid = section.querySelector('.collections-grid');
      incomplete.forEach(col => grid.appendChild(createCollectionCard(col)));
      elements.collectionsGrid.appendChild(section);
    }
  }

  // --- 7. Rating Difference: Scatter Plot & Styled Columns ---
  function renderScatterDiffChart(movies) {
    const canvas = document.getElementById('scatterDiffChart');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (state.charts.scatter) state.charts.scatter.destroy();

    // Prepare points with valid IMDb ratings
    const validMovies = (movies || []).filter(m => m.rating !== null && m.imdb_scaled !== null && (m.imdb_votes || 0) >= 200);

    const scatterData = validMovies.map(m => {
      const diff = m.diff || 0;
      let pointColor = 'rgba(154, 176, 196, 0.7)';
      if (diff >= 0.5) pointColor = chartPalette.green;
      else if (diff <= -0.5) pointColor = chartPalette.blue;

      return {
        x: m.imdb_scaled,
        y: m.rating,
        title: m.title,
        year: m.year,
        diff: diff,
        imdb_rating: m.imdb_rating,
        pointColor: pointColor,
        movieRef: m
      };
    });

    state.charts.scatter = new Chart(ctx, {
      type: 'scatter',
      data: {
        datasets: [
          {
            label: 'Films',
            data: scatterData,
            backgroundColor: (ctx) => ctx.raw?.pointColor || chartPalette.green,
            borderColor: 'rgba(0,0,0,0.4)',
            borderWidth: 1,
            pointRadius: 5,
            pointHoverRadius: 8
          },
          // 45 degree agreement reference line y = x
          {
            label: 'Perfect Agreement (y = x)',
            data: [
              { x: 0.5, y: 0.5 },
              { x: 5.0, y: 5.0 }
            ],
            borderColor: 'rgba(255, 255, 255, 0.25)',
            borderDash: [5, 5],
            pointRadius: 0,
            fill: false,
            showLine: true
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: {
          mode: 'nearest',
          intersect: true
        },
        onClick: (event, activeElements) => {
          if (activeElements && activeElements.length > 0) {
            const el = activeElements[0];
            if (el.datasetIndex === 0) {
              const pt = scatterData[el.index];
              if (pt && pt.movieRef) openModal(pt.movieRef);
            }
          }
        },
        plugins: {
          legend: {
            display: true,
            labels: { color: chartPalette.text, font: { family: 'Plus Jakarta Sans', size: 11 } }
          },
          tooltip: {
            mode: 'nearest',
            intersect: true,
            displayColors: false,
            backgroundColor: 'rgba(12, 15, 18, 0.95)',
            titleColor: '#fff',
            bodyColor: '#38bdf8',
            borderColor: 'rgba(99, 102, 241, 0.45)',
            borderWidth: 1,
            padding: 10,
            callbacks: {
              title: (items) => {
                const seen = new Set();
                const titles = [];
                items.forEach(item => {
                  const pt = item.raw;
                  if (pt && pt.title) {
                    const key = pt.movieRef?.id ?? `${pt.title} (${pt.year})`;
                    if (!seen.has(key)) {
                      seen.add(key);
                      titles.push(`${pt.title} (${pt.year})`);
                    }
                  }
                });
                if (titles.length > 6) {
                  return [...titles.slice(0, 6), `+ ${titles.length - 6} more`];
                }
                return titles;
              },
              label: () => null,
              afterBody: (items) => {
                const filmItems = items.filter(i => i.raw && i.raw.title);
                if (filmItems.length === 0) return [];
                const pt = filmItems[0].raw;
                const sign = pt.diff > 0 ? '+' : '';
                const lines = [
                  `Your Rating: ${pt.y}★`,
                  `IMDb Score: ${pt.imdb_rating}/10 (${pt.x}★)`,
                  `Divergence: ${sign}${pt.diff}★`
                ];
                return lines;
              }
            }
          }
        },
        scales: {
          x: {
            min: 0.5,
            max: 5.0,
            title: { display: true, text: 'IMDb Consensus (Scaled to 5★)', color: chartPalette.text },
            grid: { color: chartPalette.grid },
            ticks: { color: chartPalette.text }
          },
          y: {
            min: 0.5,
            max: 5.0,
            title: { display: true, text: 'Your Letterboxd Rating (★)', color: chartPalette.text },
            grid: { color: chartPalette.grid },
            ticks: { color: chartPalette.text }
          }
        }
      }
    });
  }

  function renderTasteDivergence(diffData) {
    if (!diffData) return;

    // You loved more
    elements.youLovedMoreList.innerHTML = '';
    (diffData.you_loved_more || []).forEach(movie => {
      elements.youLovedMoreList.appendChild(createDiffRow(movie, true));
    });

    // IMDb loved more
    elements.imdbLovedMoreList.innerHTML = '';
    (diffData.imdb_loved_more || []).forEach(movie => {
      elements.imdbLovedMoreList.appendChild(createDiffRow(movie, false));
    });
  }

  function createDiffRow(movie, isPositive) {
    const row = document.createElement('div');
    row.className = 'diff-item-row';
    const posterUrl = getPosterUrl(movie.poster_path, POSTER_SIZE_THUMB);
    const diffText = (movie.diff != null ? (movie.diff >= 0 ? `+${movie.diff}` : `${movie.diff}`) : '0') + '★';

    row.innerHTML = `
      ${posterUrl ? `<img src="${posterUrl}" class="diff-poster-thumb" alt="${movie.title}" loading="lazy">` : `<div class="diff-poster-thumb"></div>`}
      <div class="diff-item-info">
        <div class="diff-item-title" title="${movie.title}">${movie.title}</div>
        <div class="diff-item-meta">
          <span>${movie.year}</span>
          <span>&bull;</span>
          <span class="rating-badge-user">${movie.your_rating}★</span>
          <span>vs</span>
          <span class="rating-badge-imdb">IMDb ${movie.imdb_rating}</span>
        </div>
      </div>
      <div class="diff-score-pills">
        <span class="diff-value-pill ${isPositive ? 'positive' : 'negative'}">${diffText}</span>
      </div>
    `;

    row.addEventListener('click', () => {
      const fullMovie = state.movies.find(m => m.id === movie.id);
      openModal(fullMovie || movie);
    });

    return row;
  }

  // --- 8. Filter & Explorer State Logic ---
  function setFilter(type, value, label) {
    state.activeFilter = { type, value, label };
    state.displayedCount = state.pageSize;
    applyFilterAndRender();
  }

  function clearFilter() {
    state.activeFilter = null;
    state.displayedCount = state.pageSize;
    applyFilterAndRender();
  }

  function applyFilterAndRender() {
    let result = [...state.movies];

    // 1. Active Filter from charts / collections
    if (state.activeFilter) {
      const { type, value } = state.activeFilter;
      if (type === 'rating') {
        result = result.filter(m => m.rating === value);
      } else if (type === 'decade') {
        const dStart = Number(value);
        result = result.filter(m => m.year >= dStart && m.year < dStart + 10);
      } else if (type === 'year') {
        result = result.filter(m => m.year === Number(value));
      } else if (type === 'genre') {
        result = result.filter(m => (m.genres || []).includes(value));
      } else if (type === 'director') {
        result = result.filter(m => (m.directors || []).includes(value));
      } else if (type === 'actor') {
        result = result.filter(m => (m.cast || []).includes(value));
      } else if (type === 'country') {
        result = result.filter(m => (m.countries || []).includes(value));
      } else if (type === 'language') {
        result = result.filter(m => m.language === value || m.language_code === value);
      } else if (type === 'collection') {
        result = result.filter(m => m.collection_id === value);
      } else if (type === 'company') {
        result = result.filter(m => (m.companies || []).includes(value));
      }
    }

    // 2. Quick Filters
    if (state.quickFilter === 'liked') {
      result = result.filter(m => !!m.liked);
    } else if (state.quickFilter === 'five_stars') {
      result = result.filter(m => m.rating === 5.0);
    } else if (state.quickFilter === 'four_plus') {
      result = result.filter(m => m.rating >= 4.0);
    } else if (state.quickFilter === 'unrated') {
      result = result.filter(m => m.rating === null || m.rating === undefined);
    } else if (state.quickFilter === 'divergent') {
      result = result.filter(m => m.diff !== null && Math.abs(m.diff) >= 1.0);
    } else if (state.quickFilter === 'franchise') {
      result = result.filter(m => !!m.collection_id);
    } else if (state.quickFilter === 'decade_2020s') {
      result = result.filter(m => m.year >= 2020);
    } else if (state.quickFilter === 'decade_2010s') {
      result = result.filter(m => m.year >= 2010 && m.year < 2020);
    } else if (state.quickFilter === 'decade_2000s') {
      result = result.filter(m => m.year >= 2000 && m.year < 2010);
    }

    // 3. Search Query
    if (state.searchQuery.trim() !== '') {
      const q = state.searchQuery.toLowerCase().trim();
      result = result.filter(m => {
        const titleMatch = m.title.toLowerCase().includes(q);
        const yearMatch = String(m.year).includes(q);
        const dirMatch = (m.directors || []).some(d => d.toLowerCase().includes(q));
        const castMatch = (m.cast || []).some(a => a.toLowerCase().includes(q));
        const genreMatch = (m.genres || []).some(g => g.toLowerCase().includes(q));
        const countryMatch = (m.countries || []).some(c => c.toLowerCase().includes(q));
        const companyMatch = (m.companies || []).some(c => c.toLowerCase().includes(q));
        return titleMatch || yearMatch || dirMatch || castMatch || genreMatch || countryMatch || companyMatch;
      });
    }

    // 4. Sort
    result.sort((a, b) => {
      switch (state.sortBy) {
        case 'rated_date_desc':
          return (b.rated_date || '').localeCompare(a.rated_date || '');
        case 'rating_desc':
          return (b.rating ?? -1) - (a.rating ?? -1);
        case 'rating_asc':
          return (a.rating ?? 99) - (b.rating ?? 99);
        case 'year_desc':
          return (b.year || 0) - (a.year || 0);
        case 'year_asc':
          return (a.year || 0) - (b.year || 0);
        case 'imdb_rating_desc':
          return (b.imdb_rating || 0) - (a.imdb_rating || 0);
        case 'diff_desc':
          return (b.diff ?? -99) - (a.diff ?? -99);
        case 'diff_asc':
          return (a.diff ?? 99) - (b.diff ?? 99);
        case 'runtime_desc':
          return (b.runtime || 0) - (a.runtime || 0);
        case 'title_asc':
          return a.title.localeCompare(b.title);
        default:
          return 0;
      }
    });

    state.filteredMovies = result;

    // Filter Ribbon Display
    if (state.activeFilter) {
      elements.activeFilterRibbon.classList.remove('hidden');
      elements.filterDescriptionText.innerHTML = `Active Filter: <strong>${state.activeFilter.label}</strong>`;
      elements.filterCountPill.textContent = `${result.length} films`;
    } else {
      elements.activeFilterRibbon.classList.add('hidden');
    }

    elements.resultCountBadge.textContent = `Showing ${Math.min(state.displayedCount, result.length)} of ${result.length} films`;

    renderMoviesList();
  }

  // --- Render Movie Cards (Smaller View - NO IMDb, NO Rating Diff) ---
  function renderMoviesList() {
    const container = elements.moviesContainer;
    container.innerHTML = '';

    const moviesToRender = state.filteredMovies.slice(0, state.displayedCount);

    if (moviesToRender.length === 0) {
      container.innerHTML = `
        <div class="empty-state" style="grid-column: 1 / -1;">
          <div class="empty-state-icon">🍿</div>
          <h3>No films match your criteria</h3>
          <p>Try clearing filters or adjusting your search keyword.</p>
        </div>
      `;
      elements.btnLoadMore.classList.add('hidden');
      return;
    }

    if (state.viewMode === 'grid') {
      container.className = 'movies-container grid-view';
      moviesToRender.forEach(m => container.appendChild(createMovieCard(m)));
    } else {
      container.className = 'movies-container table-view';
      const headerRow = document.createElement('div');
      headerRow.className = 'movie-table-row table-header';
      headerRow.innerHTML = `
        <span></span>
        <span>Title</span>
        <span>Year</span>
        <span>Your Rating</span>
        <span>IMDb</span>
        <span>Director</span>
        <span>Runtime</span>
      `;
      container.appendChild(headerRow);
      moviesToRender.forEach(m => container.appendChild(createMovieTableRow(m)));
    }

    if (state.displayedCount < state.filteredMovies.length) {
      elements.btnLoadMore.classList.remove('hidden');
      elements.btnLoadMore.textContent = `Load More (${state.filteredMovies.length - state.displayedCount} remaining)`;
    } else {
      elements.btnLoadMore.classList.add('hidden');
    }
  }

  // Smaller movie card: ONLY poster, title, year, runtime, and your Letterboxd rating!
  function createMovieCard(movie) {
    const card = document.createElement('div');
    card.className = 'movie-card';
    const posterUrl = getPosterUrl(movie.poster_path, POSTER_SIZE_GRID);

    card.innerHTML = `
      <div class="movie-poster-box">
        ${posterUrl 
          ? `<img src="${posterUrl}" class="movie-poster-img" alt="${movie.title}" loading="lazy" onerror="this.onerror=null; this.parentElement.innerHTML='<div class=\\'movie-poster-fallback\\'><div class=\\'fallback-icon\\'>🎬</div><div class=\\'fallback-title\\'>${movie.title.replace(/'/g, "\\'")}</div></div>';">` 
          : `<div class="movie-poster-fallback">
              <div class="fallback-icon">🎬</div>
              <div class="fallback-title">${movie.title}</div>
             </div>`
        }
        <div class="floating-rating-pill">
          ${formatStars(movie.rating)}
        </div>
        ${movie.liked ? `<div class="floating-liked-badge" title="Liked on Letterboxd"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg></div>` : ''}
      </div>
      <div class="movie-card-body">
        <div class="movie-card-title" title="${movie.title}">${movie.title}</div>
        <div class="movie-card-meta">
          <span>${movie.year}</span>
          <span>${movie.runtime ? `${movie.runtime}m` : ''}</span>
        </div>
      </div>
    `;

    card.addEventListener('click', () => openModal(movie));
    return card;
  }

  function createMovieTableRow(movie) {
    const row = document.createElement('div');
    row.className = 'movie-table-row';
    const posterUrl = getPosterUrl(movie.poster_path, POSTER_SIZE_THUMB);
    const mainDir = (movie.directors && movie.directors.length > 0) ? movie.directors[0] : '-';

    row.innerHTML = `
      ${posterUrl ? `<img src="${posterUrl}" class="table-poster-thumb" alt="${movie.title}" loading="lazy">` : `<div class="table-poster-thumb"></div>`}
      <div style="font-weight: 700; color: #fff; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${movie.liked ? '<span class="table-liked-heart" title="Liked">&hearts;</span> ' : ''}${movie.title}</div>
      <div style="color: var(--text-muted);">${movie.year}</div>
      <div style="color: var(--accent-lb-green); font-weight: 700;">${formatStars(movie.rating)}</div>
      <div>${movie.imdb_rating ? `<span class="rating-badge-imdb">${movie.imdb_rating}</span>` : '-'}</div>
      <div style="color: var(--text-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${mainDir}</div>
      <div style="color: var(--text-muted);">${movie.runtime ? `${movie.runtime}m` : '-'}</div>
    `;

    row.addEventListener('click', () => openModal(movie));
    return row;
  }

  // --- Modal Dialog (Full View) ---
  function openModal(movie) {
    elements.modalTitle.textContent = movie.title;
    elements.modalYear.textContent = movie.year;
    if (elements.modalReleaseDate) {
      elements.modalReleaseDate.textContent = movie.release_date || (movie.year ? String(movie.year) : 'Release unknown');
    }
    elements.modalRuntime.textContent = movie.runtime ? `${movie.runtime} min` : 'Runtime unknown';
    elements.modalLanguage.textContent = movie.language || movie.language_code || 'Unknown';

    if (elements.modalLiked) {
      elements.modalLiked.classList.toggle('hidden', !movie.liked);
    }

    if (movie.collection_name) {
      elements.modalCollection.classList.remove('hidden');
      elements.modalCollection.textContent = `Franchise: ${movie.collection_name}`;
    } else {
      elements.modalCollection.classList.add('hidden');
    }

    const posterUrl = getPosterUrl(movie.poster_path, POSTER_SIZE_GRID);
    if (posterUrl) {
      elements.modalPoster.src = posterUrl;
      elements.modalPoster.style.display = 'block';
    } else {
      elements.modalPoster.style.display = 'none';
    }

    const backdropUrl = getBackdropUrl(movie.backdrop_path);
    if (backdropUrl) {
      elements.modalBanner.style.backgroundImage = `url('${backdropUrl}')`;
    } else {
      elements.modalBanner.style.backgroundImage = 'none';
      elements.modalBanner.style.background = '#191e24';
    }

    // Ratings Box
    elements.modalUserRating.textContent = formatStars(movie.rating);
    elements.modalRatedDate.textContent = movie.rated_date ? `Logged: ${movie.rated_date}` : '';

    if (movie.imdb_rating) {
      elements.modalImdbRating.textContent = `${movie.imdb_rating} / 10`;
      elements.modalImdbVotes.textContent = movie.imdb_votes ? `${movie.imdb_votes.toLocaleString()} votes` : '';
      elements.modalDiffSummary.style.display = 'flex';

      const diff = movie.diff;
      const diffValEl = elements.modalDiffSummary.querySelector('.diff-val');
      const diffNoteEl = elements.modalDiffSummary.querySelector('.diff-note');

      if (diff !== null) {
        diffValEl.textContent = (diff >= 0 ? `+${diff}` : `${diff}`) + '★';
        diffValEl.className = `diff-val ${diff >= 0 ? 'positive' : 'negative'}`;
        diffNoteEl.textContent = diff > 0 ? 'You rated higher than IMDb' : (diff < 0 ? 'IMDb rated higher than you' : 'Matched rating');
      }
    } else {
      elements.modalImdbRating.textContent = 'N/A';
      elements.modalImdbVotes.textContent = '';
      elements.modalDiffSummary.style.display = 'none';
    }

    populateChips(elements.modalDirectors, movie.directors, 'director');
    populateChips(elements.modalCast, movie.cast, 'actor');
    populateChips(elements.modalGenres, movie.genres, 'genre');
    populateChips(elements.modalCountries, movie.countries, 'country');
    if (elements.modalCompanies) {
      populateChips(elements.modalCompanies, movie.companies, 'company');
    }

    if (movie.uri) {
      elements.modalLetterboxdLink.href = movie.uri;
      elements.modalLetterboxdLink.style.display = 'inline-flex';
    } else {
      elements.modalLetterboxdLink.style.display = 'none';
    }

    if (movie.imdb_id) {
      elements.modalImdbLink.href = `https://www.imdb.com/title/${movie.imdb_id}/`;
      elements.modalImdbLink.style.display = 'inline-flex';
    } else {
      elements.modalImdbLink.style.display = 'none';
    }

    elements.movieModal.classList.remove('hidden');
    document.body.style.overflow = 'hidden';
  }

  function closeModal() {
    elements.movieModal.classList.add('hidden');
    document.body.style.overflow = 'auto';
  }

  function populateChips(container, items, filterType) {
    container.innerHTML = '';
    if (!items || items.length === 0) {
      container.innerHTML = '<span style="color: var(--text-muted); font-size: 0.8rem;">None recorded</span>';
      return;
    }
    items.forEach(item => {
      const chip = document.createElement('span');
      chip.className = 'info-chip';
      chip.textContent = item;
      chip.title = `Click to filter films by ${item}`;
      chip.addEventListener('click', () => {
        closeModal();
        setFilter(filterType, item, `${filterType.charAt(0).toUpperCase() + filterType.slice(1)}: ${item}`);
        switchView('explorer');
      });
      container.appendChild(chip);
    });
  }

  // --- Event Listeners ---
  function setupEventListeners() {
    // Sidebar Navigation Click
    elements.navItems.forEach(item => {
      item.addEventListener('click', () => {
        const view = item.dataset.view;
        if (view) switchView(view);
      });
    });

    // Mobile Hamburger
    elements.mobileMenuToggle.addEventListener('click', () => {
      elements.sidebar.classList.toggle('open');
    });

    // Jump to Explorer buttons
    elements.btnJumpExplorer.addEventListener('click', () => switchView('explorer'));
    elements.btnViewFiltered.addEventListener('click', () => switchView('explorer'));

    // Overview Quick Jump Cards
    elements.quickFiveStarsCard.addEventListener('click', () => {
      state.quickFilter = 'five_stars';
      updateQuickPillState('five_stars');
      applyFilterAndRender();
      switchView('explorer');
    });

    elements.quickFourPlusCard.addEventListener('click', () => {
      state.quickFilter = 'four_plus';
      updateQuickPillState('four_plus');
      applyFilterAndRender();
      switchView('explorer');
    });

    elements.quickCollectionsCard.addEventListener('click', () => {
      switchView('collections');
    });

    elements.quickDivergenceCard.addEventListener('click', () => {
      switchView('taste');
    });

    // Modal Close
    elements.modalCloseBtn.addEventListener('click', closeModal);
    elements.movieModal.addEventListener('click', (e) => {
      if (e.target === elements.movieModal) closeModal();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') closeModal();
    });

    // Clear Filter Ribbon
    elements.btnClearFilter.addEventListener('click', clearFilter);

    // Search Input
    elements.searchInput.addEventListener('input', (e) => {
      state.searchQuery = e.target.value;
      if (state.searchQuery.length > 0) {
        elements.btnClearSearch.classList.remove('hidden');
      } else {
        elements.btnClearSearch.classList.add('hidden');
      }
      state.displayedCount = state.pageSize;
      applyFilterAndRender();
    });

    elements.btnClearSearch.addEventListener('click', () => {
      elements.searchInput.value = '';
      state.searchQuery = '';
      elements.btnClearSearch.classList.add('hidden');
      state.displayedCount = state.pageSize;
      applyFilterAndRender();
    });

    // Sort Select
    elements.sortSelect.addEventListener('change', (e) => {
      state.sortBy = e.target.value;
      applyFilterAndRender();
    });

    // View Mode Toggle
    elements.btnViewGrid.addEventListener('click', () => {
      state.viewMode = 'grid';
      elements.btnViewGrid.classList.add('active');
      elements.btnViewTable.classList.remove('active');
      renderMoviesList();
    });

    elements.btnViewTable.addEventListener('click', () => {
      state.viewMode = 'table';
      elements.btnViewTable.classList.add('active');
      elements.btnViewGrid.classList.remove('active');
      renderMoviesList();
    });

    // Quick Filter Pills
    elements.quickFilterPills.addEventListener('click', (e) => {
      const btn = e.target.closest('.pill-btn');
      if (!btn) return;
      updateQuickPillState(btn.dataset.quick);
      state.quickFilter = btn.dataset.quick;
      state.displayedCount = state.pageSize;
      applyFilterAndRender();
    });

    // Load More Button
    elements.btnLoadMore.addEventListener('click', () => {
      state.displayedCount += state.pageSize;
      renderMoviesList();
    });

    // Toggles for different views
    setupToggle('genreToggle', (mode) => {
      state.chartModes.genre = mode;
      renderGenresCharts(state.data.genres);
    });

    setupToggle('countryToggle', (mode) => {
      state.chartModes.country = mode;
      renderWorldCharts(state.data.countries, state.data.languages);
    });

    setupToggle('languageToggle', (mode) => {
      state.chartModes.language = mode;
      renderWorldCharts(state.data.countries, state.data.languages);
    });

    setupToggle('actorsToggle', (mode) => {
      state.chartModes.actors = mode;
      renderCastCharts(state.data.cast, state.data.directors);
    });

    setupToggle('actressesToggle', (mode) => {
      state.chartModes.actresses = mode;
      renderCastCharts(state.data.cast, state.data.directors);
    });

    setupToggle('directorToggle', (mode) => {
      state.chartModes.director = mode;
      renderCastCharts(state.data.cast, state.data.directors);
    });

    setupToggle('companyToggle', (mode) => {
      state.chartModes.company = mode;
      renderCompaniesChart(state.data.companies);
    });

    setupToggle('decadesToggle', (mode) => {
      state.chartModes.decades = mode;
      renderTimelineCharts(state.data.year_decade_distribution);
    });

    setupToggle('yearsToggle', (mode) => {
      state.chartModes.years = mode;
      renderTimelineCharts(state.data.year_decade_distribution);
    });

    setupToggle('topYearsToggle', (mode) => {
      state.chartModes.topYears = mode;
      renderTimelineCharts(state.data.year_decade_distribution);
    });

    // Server Action Buttons
    elements.btnRefreshStats.addEventListener('click', handleRefreshStats);
    elements.btnUpdateDB.addEventListener('click', handleUpdateDatabase);
  }

  function updateQuickPillState(quickKey) {
    elements.quickFilterPills.querySelectorAll('.pill-btn').forEach(b => {
      if (b.dataset.quick === quickKey) b.classList.add('active');
      else b.classList.remove('active');
    });
  }

  function setupToggle(containerId, callback) {
    const container = document.getElementById(containerId);
    if (!container) return;

    container.addEventListener('click', (e) => {
      const btn = e.target.closest('.toggle-btn');
      if (!btn) return;
      container.querySelectorAll('.toggle-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      callback(btn.dataset.mode);
    });
  }

  // --- Server Interaction Handlers ---
  async function handleRefreshStats() {
    const btn = elements.btnRefreshStats;
    const origHTML = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner" style="width: 14px; height: 14px; border-width: 2px;"></span> Refreshing...`;

    try {
      if (window.location.protocol.startsWith('http')) {
        const res = await fetch('/api/refresh-stats', { method: 'POST' });
        const json = await res.json();
        if (res.ok && json.data) {
          loadData(json.data);
          showToast('Stats refreshed successfully!');
        } else {
          showToast(json.error || 'Failed to refresh stats', true);
        }
      } else {
        window.location.reload();
      }
    } catch (err) {
      showToast('Error: ' + err.message, true);
    } finally {
      btn.disabled = false;
      btn.innerHTML = origHTML;
    }
  }

  async function handleUpdateDatabase() {
    if (!window.location.protocol.startsWith('http')) {
      alert('The database update pipeline requires the local server. Run `python run.py` in your terminal to start the server.');
      return;
    }

    try {
      const res = await fetch('/api/update-database', { method: 'POST' });
      const json = await res.json();
      if (res.status === 202) {
        startPollingJobStatus();
      } else {
        showToast(json.error || 'Could not start update job', true);
      }
    } catch (err) {
      showToast('Error communicating with server: ' + err.message, true);
    }
  }

  function startPollingJobStatus() {
    elements.jobStatusBanner.classList.remove('hidden');
    elements.jobStatusText.textContent = 'Ingesting Letterboxd CSV & enriching TMDb metadata...';

    if (state.jobPollTimer) clearInterval(state.jobPollTimer);

    state.jobPollTimer = setInterval(async () => {
      try {
        const res = await fetch('/api/status');
        if (!res.ok) return;
        const job = await res.json();

        elements.jobStatusText.textContent = job.message || 'Processing...';

        if (job.status === 'done') {
          clearInterval(state.jobPollTimer);
          setTimeout(() => elements.jobStatusBanner.classList.add('hidden'), 3500);

          const statsRes = await fetch('/api/stats');
          if (statsRes.ok) {
            const freshData = await statsRes.json();
            loadData(freshData);
          }
          showToast('Database updated & stats refreshed!');
        } else if (job.status === 'failed') {
          clearInterval(state.jobPollTimer);
          elements.jobStatusBanner.classList.add('hidden');
          showToast('Job failed: ' + (job.last_error || 'Unknown error'), true);
        }
      } catch (err) {
        console.error('Polling error:', err);
      }
    }, 2000);
  }

  function showToast(message, isError = false) {
    const toast = document.createElement('div');
    toast.style.position = 'fixed';
    toast.style.bottom = '24px';
    toast.style.right = '24px';
    toast.style.background = isError ? '#f43f5e' : '#10b981';
    toast.style.color = isError ? '#fff' : '#0c0f12';
    toast.style.fontWeight = '700';
    toast.style.padding = '12px 20px';
    toast.style.borderRadius = '8px';
    toast.style.boxShadow = '0 8px 24px rgba(0,0,0,0.5)';
    toast.style.zIndex = '9999';
    toast.style.fontFamily = 'Plus Jakarta Sans, sans-serif';
    toast.style.fontSize = '0.9rem';
    toast.style.transition = 'all 0.3s ease';
    toast.textContent = message;

    document.body.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(10px)';
      setTimeout(() => toast.remove(), 300);
    }, 3500);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();
