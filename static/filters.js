// Kriitikon valinta - Filter Functionality
// =========================================

/**
 * Debounce: liukusäätimen raahaus laukaisee raskaan suodatuksen vasta
 * kun raahaus pysähtyy hetkeksi (label päivittyy silti heti)
 */
function debounceFilter(fn, delay = 120) {
    let timer = null;
    return function (...args) {
        clearTimeout(timer);
        timer = setTimeout(() => fn.apply(this, args), delay);
    };
}

/**
 * Arvioiden määrä -suodatin (desktop + mobile)
 */
function initReviewCountFilter() {
    const slider = document.getElementById('min-reviews-slider');
    const valueDisplay = document.getElementById('min-reviews-value');
    const valueDisplayMobile = document.getElementById('min-reviews-value-mobile');
    const table = document.querySelector('table');
    const mobileCards = document.querySelectorAll('.movie-card');

    if (!slider || !valueDisplay) return;
    if (slider.dataset.initialized) return; // Prevent double initialization

    // Laske jokaisen elokuvan arvioiden määrä
    const movieReviewCounts = new Map();

    // Desktop: Laske taulukon riveiltä
    if (table) {
        const tbody = table.querySelector('tbody');
        const rows = tbody.querySelectorAll('tr');

        rows.forEach(row => {
            const movieCell = row.querySelector('.movie-col');
            if (!movieCell) return;

            const movieTitle = movieCell.textContent.trim();
            const ratingCells = row.querySelectorAll('.rating-cell');

            let reviewCount = 0;
            ratingCells.forEach(cell => {
                const hasLink = cell.querySelector('a.rating-link');
                const hasStars = cell.querySelector('.rating-stars');
                const noRating = cell.querySelector('.no-rating');

                if (hasLink || hasStars || (noRating && !noRating.textContent.includes('–'))) {
                    reviewCount++;
                }
            });

            movieReviewCounts.set(movieTitle, reviewCount);
            row.dataset.reviewCount = reviewCount;
        });
    }

    // Mobile: Laske korteista
    mobileCards.forEach(card => {
        const movieTitle = card.dataset.movie;
        const reviewItems = card.querySelectorAll('.review-item');
        const reviewCount = reviewItems.length;

        movieReviewCounts.set(movieTitle, reviewCount);
        card.dataset.reviewCount = reviewCount;
    });

    const reviewValueMapping = window.REVIEW_VALUE_MAPPING || { 1: 1, 2: 2, 3: 4, 4: 6, 5: 8 };

    function filterByReviewCount(mappedMinCount) {
        window.reviewWindow?.prepare();
        let hiddenCount = 0;

        // Desktop: Piilota rivit
        const tableEl = document.querySelector('table');
        if (tableEl) {
            const tbody = tableEl.querySelector('tbody');
            const rows = tbody.querySelectorAll('tr:not(.poster-row)');

            rows.forEach(row => {
                let count = row.dataset.reviewCount;
                if (count === undefined || count === null || count === '') {
                    let c = 0;
                    row.querySelectorAll('.rating-cell').forEach(cell => {
                        const hasLink = cell.querySelector('a.rating-link');
                        const hasStars = cell.querySelector('.rating-stars');
                        const noRating = cell.querySelector('.no-rating');

                        if (hasLink || hasStars || (noRating && !noRating.textContent.includes('–'))) {
                            c++;
                        }
                    });
                    count = c;
                    row.dataset.reviewCount = count;
                } else {
                    count = parseInt(count, 10);
                }

                if (count < mappedMinCount) {
                    row.style.display = 'none';
                    row.dataset.reviewCountFiltered = 'true';
                    hiddenCount++;
                } else {
                    delete row.dataset.reviewCountFiltered;
                    if (row.dataset.starFiltered !== 'true' && row.dataset.publicationFiltered !== 'true') {
                        row.style.display = '';
                    }
                }
            });
        }

        // Mobile: Piilota kortit
        const allMobileCards = document.querySelectorAll('.movie-card');
        allMobileCards.forEach(card => {
            let count = card.dataset.reviewCount;
            if (count === undefined || count === null || count === '') {
                count = card.querySelectorAll('.review-item').length;
                card.dataset.reviewCount = count;
            } else {
                count = parseInt(count, 10);
            }

            if (count < mappedMinCount) {
                card.style.display = 'none';
                card.dataset.reviewCountFiltered = 'true';
                hiddenCount++;
            } else {
                delete card.dataset.reviewCountFiltered;
                if (card.dataset.starFiltered !== 'true' && card.dataset.publicationFiltered !== 'true') {
                    card.style.display = '';
                }
            }
        });

        if (mappedMinCount > 1) {
            if (window.showResetButton) window.showResetButton();
        }

        if (typeof updateCriticColumnVisibility === 'function') {
            updateCriticColumnVisibility();
        }

        if (window.reconcileFacetVisibility) window.reconcileFacetVisibility();
        return hiddenCount;
    }
    window.filterByReviewCount = filterByReviewCount;

    function updateReviewWord(actualCountValue) {
        const reviewWord = document.getElementById('review-word');
        const word = actualCountValue === 1 ? 'arvostelu' : 'arvostelua';
        if (reviewWord) reviewWord.textContent = word;
        slider.title = `Vähintään ${actualCountValue} ${word}`;
        slider.setAttribute('aria-valuetext', slider.title);
    }

    // Desktop slider
    const debouncedFilterByReviewCount = debounceFilter(value => { filterByReviewCount(value); window.topUpSliderResults?.(); });
    slider.addEventListener('pointerdown', () => window.rememberSliderWindow?.());
    slider.addEventListener('keydown', () => window.rememberSliderWindow?.());
    slider.addEventListener('input', function () {
        const sliderPos = parseInt(this.value);
        const mappedValue = reviewValueMapping[sliderPos] || sliderPos;

        valueDisplay.textContent = mappedValue;
        updateReviewWord(mappedValue);

        if (valueDisplayMobile) {
            valueDisplayMobile.textContent = mappedValue;
        }

        debouncedFilterByReviewCount(mappedValue);
    });
    slider.dataset.initialized = 'true';

    // Mobile stepper buttons
    const reviewsMinusBtn = document.getElementById('reviews-minus-mobile');
    const reviewsPlusBtn = document.getElementById('reviews-plus-mobile');

    if (reviewsMinusBtn && reviewsPlusBtn && valueDisplayMobile && !reviewsMinusBtn.dataset.initialized) {
        let currentSliderPos = 1;

        const updateReviewStepper = (newSliderPos, shouldFilter = true) => {
            if (shouldFilter) window.rememberSliderWindow?.();
            currentSliderPos = Math.max(1, Math.min(5, newSliderPos));
            const mappedValue = reviewValueMapping[currentSliderPos] || currentSliderPos;
            
            valueDisplayMobile.textContent = mappedValue;
            valueDisplay.textContent = mappedValue;
            slider.value = currentSliderPos;
            updateReviewWord(mappedValue);

            if (shouldFilter) {
                filterByReviewCount(mappedValue);
                window.topUpSliderResults?.();
            }

            reviewsMinusBtn.disabled = currentSliderPos <= 1;
            reviewsPlusBtn.disabled = currentSliderPos >= 5;
        };

        reviewsMinusBtn.addEventListener('click', () => updateReviewStepper(currentSliderPos - 1));
        reviewsPlusBtn.addEventListener('click', () => updateReviewStepper(currentSliderPos + 1));

        updateReviewStepper(1, false);
        reviewsMinusBtn.dataset.initialized = 'true';
    }
}

/**
 * Tähtisuodatin
 */
function initStarFilter() {
    const starSlider = document.getElementById('star-filter-slider');
    const starValueDisplay = document.getElementById('star-filter-value');
    const starValueDisplayMobile = document.getElementById('star-filter-value-mobile');

    if (!starSlider || !starValueDisplay) return;
    if (starSlider.dataset.initialized) return; // Prevent double initialization
    
    function updateStarLabel(value) {
        const labels = {
            1: 'Vähintään ★',
            2: 'Vähintään ★★',
            3: 'Vähintään ★★★',
            4: 'Vähintään ★★★★',
            5: 'Vähintään ★★★★★'
        };
        const mobileLabels = {
            1: '★',
            2: '★★',
            3: '★★★',
            4: '★★★★',
            5: '★★★★★'
        };
        const label = labels[value] || 'Vähintään ★';
        const mobileLabel = mobileLabels[value] || '★';
        if (starValueDisplay) starValueDisplay.innerHTML = label;
        starSlider.title = `Arvosanat: ${label}`;
        starSlider.setAttribute('aria-valuetext', starSlider.title);
        if (starValueDisplayMobile) starValueDisplayMobile.innerHTML = mobileLabel;
    }

    function filterByStars(starsParam) {
        window.reviewWindow?.prepare();
        const stars = parseInt(starsParam);

        const table = document.querySelector('table');
        const allCards = document.querySelectorAll('.mobile-cards .movie-card');

        // Reset if stars <= 1
        if (stars <= 1) {
            if (table) {
                const rows = table.querySelectorAll('tbody tr:not(.poster-row)');
                rows.forEach(row => {
                    row.dataset.starFiltered = 'false';
                    if (row.dataset.reviewCountFiltered !== 'true' && row.dataset.publicationFiltered !== 'true') {
                        row.style.display = '';
                    }
                    row.querySelectorAll('.rating-cell, .rating-pill').forEach(el => el.classList.remove('dimmed'));
                });
            }
            allCards.forEach(card => {
                card.dataset.starFiltered = 'false';
                if (card.dataset.reviewCountFiltered !== 'true' && card.dataset.publicationFiltered !== 'true') {
                    card.style.display = '';
                }
                card.querySelectorAll('.review-item, .rating-pill').forEach(el => el.classList.remove('dimmed'));
            });
            
            if (typeof updateCriticColumnVisibility === 'function') updateCriticColumnVisibility();
            return;
        }

        // DESKTOP
        if (table) {
            const tbody = table.querySelector('tbody');
            const rows = tbody.querySelectorAll('tr:not(.poster-row)');
            let hiddenCount = 0;

            rows.forEach(row => {
                const movieTitle = row.querySelector('.movie-title-main')?.textContent.trim() || "???";
                const ratingCells = row.querySelectorAll('td.rating-cell');
                let hasMatchingReviewInRow = false;

                ratingCells.forEach(cell => {
                    const pills = cell.querySelectorAll('.rating-pill');
                    let cellHasMatch = false;

                    pills.forEach(pill => {
                        const starText = pill.querySelector('.rating-stars')?.textContent || pill.textContent;
                        const starCount = (starText.match(/★/g) || []).length;
                        
                        if (starCount >= stars) {
                            hasMatchingReviewInRow = true;
                            cellHasMatch = true;
                            pill.classList.remove('dimmed');
                        } else {
                            pill.classList.add('dimmed');
                        }
                    });

                    // Jos solussa on arvioita mutta mikään ei matchaa, himmennetään solu
                    if (pills.length > 0 && !cellHasMatch) {
                        cell.classList.add('dimmed');
                    } else {
                        cell.classList.remove('dimmed');
                    }
                });

                if (hasMatchingReviewInRow) {
                    row.dataset.starFiltered = 'false';
                    if (row.dataset.reviewCountFiltered !== 'true' && row.dataset.publicationFiltered !== 'true') {
                        row.style.display = '';
                    }
                } else {
                    row.dataset.starFiltered = 'true';
                    row.style.display = 'none';
                    hiddenCount++;
                }
            });
        }

        // MOBILE
        allCards.forEach(card => {
            const reviews = card.querySelectorAll('.review-item');
            let hasMatchingReviewInCard = false;

            reviews.forEach(item => {
                const ratingText = item.querySelector('.review-rating')?.textContent || "";
                const starCount = (ratingText.match(/★/g) || []).length;

                if (starCount >= stars) {
                    hasMatchingReviewInCard = true;
                    item.classList.remove('dimmed');
                    item.querySelectorAll('.rating-pill').forEach(p => p.classList.remove('dimmed'));
                } else {
                    item.classList.add('dimmed');
                    item.querySelectorAll('.rating-pill').forEach(p => p.classList.add('dimmed'));
                }
            });

            if (hasMatchingReviewInCard) {
                card.dataset.starFiltered = 'false';
                if (card.dataset.reviewCountFiltered !== 'true' && card.dataset.publicationFiltered !== 'true') {
                    card.style.display = '';
                }
            } else {
                card.dataset.starFiltered = 'true';
                card.style.display = 'none';
            }
        });

        if (typeof updateCriticColumnVisibility === 'function') {
            updateCriticColumnVisibility();
        }
        if (window.reconcileFacetVisibility) window.reconcileFacetVisibility();
    }

    // Desktop slider
    const debouncedFilterByStars = debounceFilter(value => { filterByStars(value); window.topUpSliderResults?.(); });
    starSlider.addEventListener('pointerdown', () => window.rememberSliderWindow?.());
    starSlider.addEventListener('keydown', () => window.rememberSliderWindow?.());
    starSlider.addEventListener('input', function () {
        const value = parseInt(this.value);
        updateStarLabel(value);
        debouncedFilterByStars(value);
    });
    starSlider.dataset.initialized = 'true';

    // Mobile stepper buttons
    const starsMinusBtn = document.getElementById('stars-minus-mobile');
    const starsPlusBtn = document.getElementById('stars-plus-mobile');

    if (starsMinusBtn && starsPlusBtn && !starsMinusBtn.dataset.initialized) {
        let currentValue = 1;

        const updateStarStepper = (newValue, shouldFilter = true) => {
            if (shouldFilter) window.rememberSliderWindow?.();
            currentValue = Math.max(1, Math.min(5, newValue));

            updateStarLabel(currentValue);
            starSlider.value = currentValue;

            if (shouldFilter) {
                filterByStars(currentValue);
                window.topUpSliderResults?.();
            }

            starsMinusBtn.disabled = (currentValue <= 1);
            starsPlusBtn.disabled = (currentValue >= 5);
        };

        starsMinusBtn.addEventListener('click', function (e) {
            e.preventDefault();
            e.stopPropagation();
            if (!this.disabled) {
                updateStarStepper(currentValue - 1);
            }
        });

        starsPlusBtn.addEventListener('click', function (e) {
            e.preventDefault();
            e.stopPropagation();
            if (!this.disabled) {
                updateStarStepper(currentValue + 1);
            }
        });

        updateStarStepper(1, false);
        starsMinusBtn.dataset.initialized = 'true';
    }

    // Export functions to window for testing or external access
    window.filterByStars = filterByStars;
}
window.initStarFilter = initStarFilter;

/**
 * Reset-nappi
 */
function initResetButton() {
    const resetButtonDesktop = document.getElementById('reset-filters-desktop');
    const resetButtonMobile = document.getElementById('reset-filters-mobile');

    if (!resetButtonDesktop || resetButtonDesktop.dataset.initialized) return;

    function showResetButton() {
        if (resetButtonDesktop) resetButtonDesktop.style.display = 'inline-block';
        if (resetButtonMobile) resetButtonMobile.style.display = 'flex';
    }

    function hideResetButton() {
        if (resetButtonDesktop) resetButtonDesktop.style.display = 'none';
        if (resetButtonMobile) resetButtonMobile.style.display = 'none';
    }

    function resetAllFilters() {
        window.clearFilmSearch?.();
        window.reviewWindow?.prepare();
        // Nollaa suodattimet
        const slider = document.getElementById('min-reviews-slider');
        const starSlider = document.getElementById('star-filter-slider');

        if (slider) slider.value = 1;
        if (starSlider) starSlider.value = 1;

        const valueDisplay = document.getElementById('min-reviews-value');
        const valueDisplayMobile = document.getElementById('min-reviews-value-mobile');
        const starValueDisplay = document.getElementById('star-filter-value');
        const starValueDisplayMobile = document.getElementById('star-filter-value-mobile');

        if (valueDisplay) valueDisplay.textContent = '1';
        if (valueDisplayMobile) valueDisplayMobile.textContent = '1';
        if (starValueDisplay) starValueDisplay.innerHTML = 'Vähintään ★';
        if (starValueDisplayMobile) starValueDisplayMobile.innerHTML = '★';

        const criticFilterValue = document.getElementById('critic-filter-value-mobile');
        if (criticFilterValue) criticFilterValue.textContent = 'Kaikki';

        const reviewWord = document.getElementById('review-word');
        if (reviewWord) reviewWord.textContent = 'arvostelu';

        // Nollaa suosikit-kytkimet
        const favToggleDesktop = document.getElementById('favorites-toggle-desktop');
        const favToggleMobile = document.getElementById('favorites-toggle-mobile');
        if (favToggleDesktop) favToggleDesktop.checked = false;
        if (favToggleMobile) favToggleMobile.checked = false;

        // Reset mobile stepper buttons
        const reviewsMinusBtn = document.getElementById('reviews-minus-mobile');
        const reviewsPlusBtn = document.getElementById('reviews-plus-mobile');
        const starsMinusBtn = document.getElementById('stars-minus-mobile');
        const starsPlusBtn = document.getElementById('stars-plus-mobile');

        if (reviewsMinusBtn) reviewsMinusBtn.disabled = true;
        if (reviewsPlusBtn) reviewsPlusBtn.disabled = false;
        if (starsMinusBtn) starsMinusBtn.disabled = true;
        if (starsPlusBtn) starsPlusBtn.disabled = false;

        // Palauta skrollaus
        const tableWrapper = document.querySelector('.table-wrapper');
        if (tableWrapper) {
            const originalScrollBehavior = tableWrapper.style.scrollBehavior;
            tableWrapper.style.scrollBehavior = 'auto';
            tableWrapper.scrollLeft = window.savedScrollLeft || 0;
            setTimeout(() => {
                tableWrapper.style.scrollBehavior = originalScrollBehavior;
            }, 50);
        }

        // Poista täytesarake
        if (window.removeFillerColumns) window.removeFillerColumns();

        // Nollaa leveydet
        window.originalTableWidth = 0;
        window.originalVisibleColumns = 0;

        // Desktop: Poista kaikki filtterit ja himmennykset
        const table = document.querySelector('table');
        if (table) {
            const tbody = table.querySelector('tbody');
            const allRows = tbody.querySelectorAll('tr:not(.poster-row)');
            const allCriticHeaders = table.querySelectorAll('thead th.rating-cell');

            // Poista poster-rivit
            const posterRows = tbody.querySelectorAll('.poster-row');
            posterRows.forEach(row => row.remove());

            // Näytä kaikki rivit
            allRows.forEach(row => {
                row.style.display = '';
                row.classList.remove('dimmed');
                delete row.dataset.filtered;
                delete row.dataset.starFiltered;
                delete row.dataset.reviewCountFiltered;
                const movieCell = row.querySelector('.movie-col');
                if (movieCell) {
                    movieCell.classList.remove('selected');
                    if (window.resetMovieCell) window.resetMovieCell(movieCell);
                }
            });

            // Näytä kaikki sarakkeet
            allCriticHeaders.forEach((header, idx) => {
                header.style.removeProperty('display');
                header.classList.remove('dimmed');
                header.classList.remove('filter-hidden');
                delete header.dataset.highlighted;
                delete header.dataset.filtered;
                header.style.backgroundColor = '';
                header.classList.remove('selected');

                tbody.querySelectorAll('tr').forEach(row => {
                    const cells = row.querySelectorAll('.rating-cell');
                    if (cells[idx]) {
                        cells[idx].style.removeProperty('display');
                        cells[idx].classList.remove('dimmed');
                        cells[idx].classList.remove('filter-hidden');
                        const pill = cells[idx].querySelector('.rating-pill');
                        if (pill) pill.classList.remove('dimmed');
                    }
                });
            });

            allRows.forEach(row => {
                row.querySelectorAll('.rating-cell').forEach(cell => {
                    cell.style.display = '';
                    cell.classList.remove('dimmed');
                    cell.classList.remove('filter-hidden');
                    const pill = cell.querySelector('.rating-pill');
                    if (pill) pill.classList.remove('dimmed');
                });
            });
        }

        // Mobile: Poista kaikki filtterit
        const allCards = document.querySelectorAll('.movie-card');
        const allReviewItems = document.querySelectorAll('.review-item');

        allCards.forEach(card => {
            card.style.display = '';
            delete card.dataset.filtered;
            delete card.dataset.starFiltered;
            delete card.dataset.reviewCountFiltered;
        });

        allReviewItems.forEach(item => {
            item.style.display = '';
            item.classList.remove('dimmed');
            const area = item.querySelector('.review-critic');
            const name = item.querySelector('.review-critic-name');
            if (area && name) {
                name.classList.remove('selected');
                delete area.dataset.filtered;
            }
        });

        // Footer: Poista korostukset
        const ratingFilters = document.querySelectorAll('.filter-rating');
        ratingFilters.forEach(filter => {
            filter.style.backgroundColor = '';
            filter.style.fontWeight = '';
        });

        const publicationFilters = document.querySelectorAll('.filter-publication');
        publicationFilters.forEach(filter => {
            filter.classList.remove('active');
            filter.style.backgroundColor = '';
            filter.style.fontWeight = '';
        });

        // Päivitä sarakkeiden väritys
        if (typeof updateCriticColumnVisibility === 'function') {
            updateCriticColumnVisibility();
        }

        // Palauta perusikkuna (fasettien aikana ladatut erät poistuvat)
        if (window.reconcileFacetVisibility) window.reconcileFacetVisibility();
        if (window.topUpSliderResults) window.topUpSliderResults();

        hideResetButton();
        window.updateMobileFilterSummary?.();
    }

    function isAnyFilterActive() {
        return (resetButtonDesktop && resetButtonDesktop.style.display !== 'none') ||
            (resetButtonMobile && resetButtonMobile.style.display !== 'none');
    }

    // Click-handlerit
    resetButtonDesktop.addEventListener('click', resetAllFilters);

    // Tee otsikosta klikattava reset-nappi
    const headerTitle = document.querySelector('h1');
    if (headerTitle) {
        headerTitle.style.cursor = 'pointer';
        headerTitle.title = 'Klikkaa nollataksesi kaikki hakufasetit';
        headerTitle.addEventListener('click', function () {
            resetAllFilters();
        });
    }

    // Export funktiot
    window.showResetButton = showResetButton;
    window.resetAllFilters = resetAllFilters;
    window.isAnyFilterActive = isAnyFilterActive;
    
    resetButtonDesktop.dataset.initialized = 'true';
}

/**
 * Suosikkikriitikot
 */
function initFavoriteFilter() {
    // 1. Load favorites from localStorage
    let favorites = [];
    try {
        favorites = JSON.parse(localStorage.getItem('kriitikot_favorites') || '[]');
    } catch (e) {
        console.error('Failed to load favorites', e);
    }

    // 2. Setup Toggle Functionality
    window.toggleFavorite = function (criticId, event) {
        window.reviewWindow?.prepare();
        if (event) {
            event.preventDefault();
            event.stopPropagation();
        }

        if (window.rememberSliderWindow) window.rememberSliderWindow();

        const index = favorites.indexOf(criticId);
        if (index === -1) {
            favorites.push(criticId);
        } else {
            favorites.splice(index, 1);
        }

        try {
            localStorage.setItem('kriitikot_favorites', JSON.stringify(favorites));
        } catch (e) {
            console.error('Failed to save favorites', e);
        }

        updateHeartIcons();

        // Jos suosikkifiltteri on päällä, päivitä näkymä heti
        const favToggleDesktop = document.getElementById('favorites-toggle-desktop');
        const favToggleMobile = document.getElementById('favorites-toggle-mobile');
        if ((favToggleDesktop && favToggleDesktop.checked) || (favToggleMobile && favToggleMobile.checked)) {
            filterByFavorites(true);
        }
    };

    // 3. Update UI Icons
    function updateHeartIcons() {
        // Desktop Headers
        document.querySelectorAll('th.rating-cell').forEach(th => {
            const criticId = th.dataset.criticId;
            let heart = th.querySelector('.heart-icon');

            if (!heart) {
                heart = document.createElement('button');
                heart.type = 'button';
                heart.className = 'heart-icon';
                heart.onclick = (e) => window.toggleFavorite(criticId, e);
                let bottomRow = th.querySelector('.critic-bottom-row');
                if (!bottomRow) {
                    bottomRow = document.createElement('div');
                    bottomRow.className = 'critic-bottom-row';
                    th.appendChild(bottomRow);
                }
                bottomRow.appendChild(heart);
            }

            const criticName = th.querySelector('.critic-name')?.textContent.trim() || '';
            const isFavorite = favorites.includes(criticId);
            const action = isFavorite ? 'Poista suosikkikriitikoista' : 'Merkitse suosikkikriitikoksi';
            heart.setAttribute('aria-label', `${action}: ${criticName}`);
            heart.setAttribute('aria-pressed', String(isFavorite));
            heart.title = `${action}: ${criticName}`;
            heart.classList.toggle('active', isFavorite);
            heart.textContent = isFavorite ? '♥' : '♡';
        });

        // Mobile Reviews
        document.querySelectorAll('.review-item').forEach(item => {
            const criticId = item.dataset.critic;
            const criticNameSpan = item.querySelector('.review-critic-name');

            if (criticNameSpan) {
                let heart = item.querySelector('.heart-icon');
                if (!heart) {
                    heart = document.createElement('span');
                    heart.className = 'heart-icon mobile-heart';
                    heart.tabIndex = 0; heart.setAttribute('role', 'button');
                    heart.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') window.toggleFavorite(criticId, e); };
                    heart.innerHTML = '♥';
                    heart.onclick = (e) => window.toggleFavorite(criticId, e);
                    criticNameSpan.parentNode.insertBefore(heart, criticNameSpan.nextSibling);
                }

                if (favorites.includes(criticId)) {
                    heart.setAttribute('aria-label', 'Poista suosikkikriitikoista'); heart.setAttribute('aria-pressed', 'true');
                heart.classList.add('active');
                    heart.innerHTML = '❤️';
                } else {
                    heart.setAttribute('aria-label', 'Merkitse suosikkikriitikoksi'); heart.setAttribute('aria-pressed', 'false');
                heart.classList.remove('active');
                    heart.innerHTML = '♡';
                }
            }
        });
    }

    // 4. Filtering Logic
    window.filterByFavorites = function (enabled) {
        window.reviewWindow?.prepare();
        // Desktop
        const table = document.querySelector('table');
        if (table) {
            if (typeof updateCriticColumnVisibility === 'function') {
                updateCriticColumnVisibility();
            }
        }

        // Mobile
        const allCards = document.querySelectorAll('.movie-card');
        allCards.forEach(card => {
            const reviews = card.querySelectorAll('.review-item');
            let hasVisibleReviews = false;

            reviews.forEach(review => {
                const criticId = review.dataset.critic;
                if (enabled && !favorites.includes(criticId)) {
                    review.style.display = 'none';
                    review.dataset.favoriteFiltered = 'true';
                } else {
                    delete review.dataset.favoriteFiltered;
                    // Palauta näkyviin vain jos ei muita filttereitä (tähdet)
                    if (!review.dataset.starFiltered) {
                        review.style.display = '';
                        hasVisibleReviews = true;
                    }
                }
            });

            if (enabled && !hasVisibleReviews) {
                card.style.display = 'none';
            } else if (!enabled) {
                if (!card.dataset.starFiltered && !card.dataset.reviewCountFiltered) {
                    card.style.display = '';
                }
            }
        });

        if (enabled) {
            if (window.showResetButton) window.showResetButton();
        }
        if (window.reconcileFacetVisibility) window.reconcileFacetVisibility();
        if (window.topUpSliderResults) window.topUpSliderResults();
    };

    // Toggle Event Listeners
    const favToggleDesktop = document.getElementById('favorites-toggle-desktop');
    const favToggleMobile = document.getElementById('favorites-toggle-mobile');

    if (favToggleDesktop && !favToggleDesktop.dataset.initialized) {
        function handleToggleChange(e) {
            if (window.rememberSliderWindow) window.rememberSliderWindow();
            const checked = e.target.checked;
            if (favToggleDesktop) favToggleDesktop.checked = checked;
            if (favToggleMobile) favToggleMobile.checked = checked;

            filterByFavorites(checked);
        }

        favToggleDesktop.addEventListener('change', handleToggleChange);
        if (favToggleMobile) favToggleMobile.addEventListener('change', handleToggleChange);
        
        favToggleDesktop.dataset.initialized = 'true';
    }

    // Initial render
    updateHeartIcons();

    // Export helper to check if a critic is favorite (for app.js)
    window.isFavoriteCritic = function (criticId) {
        return favorites.includes(criticId);
    };

    // Export toggle status helper
    window.isFavoritesFilterActive = function () {
        return (favToggleDesktop && favToggleDesktop.checked) ||
            (favToggleMobile && favToggleMobile.checked);
    };
}

let fillerRefreshTimer;
function applyPublicationFilter(publications) {
    window.reviewWindow?.prepare();
    const allCards = document.querySelectorAll('.movie-card');
    const table = document.querySelector('table');
    const noFilter = !publications || publications.length === 0;

    // Mobile cards
    allCards.forEach(card => {
        const cardReviews = card.querySelectorAll('.review-item');
        let hasMatchingReview = false;

        cardReviews.forEach(item => {
            if (noFilter) {
                item.style.display = '';
                hasMatchingReview = true;
            } else {
                const mediaElement = item.querySelector('.review-media');
                const mediaText = mediaElement ? mediaElement.textContent.trim().toUpperCase() : '';

                const matches = publications.some(pub =>
                    (window.pubShortOf ? window.pubShortOf(mediaText) : mediaText) === pub.toUpperCase());

                if (matches) {
                    item.style.display = '';
                    hasMatchingReview = true;
                } else {
                    item.style.display = 'none';
                }
            }
        });

        if (noFilter) {
            delete card.dataset.publicationFiltered;
            if (card.dataset.starFiltered !== 'true' && card.dataset.reviewCountFiltered !== 'true') {
                card.style.display = '';
            }
        } else {
            if (hasMatchingReview) {
                delete card.dataset.publicationFiltered;
                if (card.dataset.starFiltered !== 'true' && card.dataset.reviewCountFiltered !== 'true') {
                    card.style.display = '';
                }
            } else {
                card.dataset.publicationFiltered = 'true';
                card.style.display = 'none';
            }
        }
    });

    // Desktop table
    if (table) {
        const tbody = table.querySelector('tbody');
        const allRows = tbody.querySelectorAll('tr:not(.poster-row)');
        const thead = table.querySelector('thead');
        const criticHeaders = Array.from(thead.querySelectorAll('th.rating-cell'));
        const criticMatchesByIndex = new Map(criticHeaders.map(header => {
            const media = header.querySelector('.critic-media');
            const pubs = media ? media.textContent.trim().toUpperCase().split(', ') : [];
            return [header.cellIndex, noFilter || publications.some(pub => pubs.includes(pub.toUpperCase()))];
        }));

        allRows.forEach(row => {
            const ratingCells = row.querySelectorAll('.rating-cell');
            let hasVisibleRating = false;

            ratingCells.forEach(cell => {
                const cellIndex = cell.cellIndex;
                if (criticMatchesByIndex.has(cellIndex)) {
                    const criticMatches = criticMatchesByIndex.get(cellIndex);

                    const cellReviews = cell.querySelectorAll('[data-publication]');
                    let cellHasVisibleReview = false;

                    cellReviews.forEach(rev => {
                        const revPub = window.pubShortOf ? window.pubShortOf(rev.dataset.publication) : (rev.dataset.publication || '').toUpperCase();
                        const matchesRev = noFilter || publications.some(pub => revPub === pub.toUpperCase());

                        if (matchesRev) {
                            rev.style.display = '';
                            if (rev.tagName !== 'BR') cellHasVisibleReview = true;
                        } else {
                            rev.style.display = 'none';
                        }
                    });

                    if (criticMatches && (noFilter || cellHasVisibleReview)) {
                        hasVisibleRating = true;
                    }
                }
            });

            if (noFilter) {
                delete row.dataset.publicationFiltered;
                const isStarFiltered = row.dataset.starFiltered === 'true';
                const isCountFiltered = row.dataset.reviewCountFiltered === 'true';
                if (!isStarFiltered && !isCountFiltered) {
                    row.style.display = '';
                }
            } else {
                if (hasVisibleRating) {
                    delete row.dataset.publicationFiltered;
                    const isStarFiltered = row.dataset.starFiltered === 'true';
                    const isCountFiltered = row.dataset.reviewCountFiltered === 'true';
                    if (!isStarFiltered && !isCountFiltered) {
                        row.style.display = '';
                    }
                } else {
                    row.dataset.publicationFiltered = 'true';
                    row.style.display = 'none';
                }
            }
        });

        if (typeof updateCriticColumnVisibility === 'function') {
            updateCriticColumnVisibility();
        }

        if (window.reconcileFacetVisibility) window.reconcileFacetVisibility();
        clearTimeout(fillerRefreshTimer);
        fillerRefreshTimer = setTimeout(() => {
            window.reviewWindow?.prepare();
            if (window.removeFillerColumns) window.removeFillerColumns();
            if (window.addFillerColumns) window.addFillerColumns();
        }, 50);
    }
}

// One final intersection after legacy facet helpers. Never clear another facet.
function reconcileFacetVisibility() {
    if (window.facetReapplyDepth) return;
    window.reviewWindow?.prepare();
    const selected = document.querySelector('thead th.rating-cell[data-filtered="true"]');
    const criticId = selected?.dataset.criticId;

    // Performance optimization: collect active publications into a Set once.
    // Set.has() is O(1) compared to repeated Array.includes() lookups across every review element.
    const pubButtons = document.querySelectorAll('.filter-publication.active, .media-filter-btn.active');
    let pubsSet = null;
    if (pubButtons.length > 0) {
        pubsSet = new Set();
        for (let i = 0; i < pubButtons.length; i++) {
            const pubName = (pubButtons[i].dataset.publication || '').toUpperCase();
            if (pubName) pubsSet.add(pubName);
        }
    }

    const minStars = Number(document.getElementById('star-filter-slider')?.value || 1);
    const hasMinStars = minStars > 1;
    const favorites = window.isFavoritesFilterActive?.();
    const isFavCritic = window.isFavoriteCritic;
    const pubShort = window.pubShortOf;

    // Fast-path match predicate with hoisted functions and pre-evaluated branch conditions
    const matches = (id, pub, stars) => (!criticId || id === criticId) &&
        (!favorites || (isFavCritic && isFavCritic(id))) &&
        (!pubsSet || pubsSet.has(pubShort ? pubShort(pub) : (pub || '').toUpperCase())) &&
        (!hasMinStars || stars >= minStars);

    const chosenCard = document.querySelector('.movie-card[data-filtered="true"]');
    const cards = document.querySelectorAll('.movie-card');
    for (let c = 0; c < cards.length; c++) {
        const card = cards[c];
        let visible = false;
        const items = card.querySelectorAll('.review-item');
        for (let i = 0; i < items.length; i++) {
            const item = items[i];
            const starSpan = item.querySelector('.rating-stars');
            const stars = starSpan ? starSpan.textContent.trim().length : 0;
            const pub = item.dataset.publication || (item.querySelector('.review-media')?.textContent.trim());
            const ok = matches(item.dataset.critic, pub, stars);
            item.style.display = ok ? '' : 'none';
            if (ok) visible = true;
        }
        card.style.display = visible && (!window.matchesFilmSearch || window.matchesFilmSearch(card.dataset.movie)) && card.dataset.reviewCountFiltered !== 'true' && (!chosenCard || card === chosenCard) ? '' : 'none';
    }

    const headers = document.querySelectorAll('thead th.rating-cell');
    // Pre-cache critic metadata by cellIndex once per reconcile pass instead of
    // querying each header's .critic-media across all rows x columns.
    // Also update aria-pressed in the same pass to avoid a second loop over headers.
    const headerInfoByCellIndex = new Map();
    for (let h = 0; h < headers.length; h++) {
        const head = headers[h];
        const mediaEl = head.querySelector('.critic-media');
        headerInfoByCellIndex.set(head.cellIndex, {
            criticId: head.dataset.criticId,
            media: mediaEl ? (mediaEl.dataset.publications || mediaEl.textContent.trim()) : ''
        });
        head.querySelector('.critic-name')?.setAttribute('aria-pressed', String(head === selected));
    }

    const chosenMovie = document.querySelector('tbody tr[data-filtered="true"]');
    const rows = document.querySelectorAll('tbody tr:not(.poster-row)');
    for (let r = 0; r < rows.length; r++) {
        const row = rows[r];
        let visible = false;
        // Query reviews directly on the row rather than iterating through 89 empty cells.
        // Movies have ~3.5 reviews on average, cutting inner checks from ~26,500 down to ~1,000.
        const reviewElements = row.querySelectorAll('.rating-pill, .no-rating');
        for (let j = 0; j < reviewElements.length; j++) {
            const review = reviewElements[j];
            const cell = review.closest('td');
            const headerInfo = cell ? headerInfoByCellIndex.get(cell.cellIndex) : null;
            const pub = review.dataset.publication || headerInfo?.media;
            const starSpan = review.querySelector('.rating-stars');
            const stars = starSpan ? starSpan.textContent.trim().length : 0;
            const ok = matches(headerInfo?.criticId, pub, stars);
            review.style.display = ok ? '' : 'none';
            if (ok) visible = true;
        }
        row.style.display = visible && row.dataset.reviewCountFiltered !== 'true' && (!chosenMovie || row === chosenMovie) ? '' : 'none';
    }

    // Sovella eränäkyvyys (fasettien osumat FACET_REVIEW_BATCH-erissä)
    if (window.applyFacetBatchVisibility) window.applyFacetBatchVisibility();
}
window.reconcileFacetVisibility = reconcileFacetVisibility;

function reapplyAllFacets() {
    window.reviewWindow?.prepare();
    window.facetReapplyDepth = (window.facetReapplyDepth || 0) + 1;
    try {
        // 1. Minimum number of reviews
        const reviewSlider = document.getElementById('min-reviews-slider');
        if (reviewSlider) {
            const sliderPos = parseInt(reviewSlider.value, 10);
            const reviewValueMapping = window.REVIEW_VALUE_MAPPING || { 1: 1, 2: 2, 3: 4, 4: 6, 5: 8 };
            const mappedValue = reviewValueMapping[sliderPos] || sliderPos;
            if (typeof window.filterByReviewCount === 'function') {
                window.filterByReviewCount(mappedValue);
            }
        }

        // 2. Minimum stars
        const starSlider = document.getElementById('star-filter-slider');
        if (starSlider) {
            const starValue = parseInt(starSlider.value, 10);
            if (typeof window.filterByStars === 'function') {
                window.filterByStars(starValue);
            }
        }

        // 3. Outlet / publication
        const activePubButtons = document.querySelectorAll('.filter-publication.active, .media-filter-btn.active');
        const activePubs = Array.from(new Set(Array.from(activePubButtons).map(btn => btn.dataset.publication)));
        if (typeof window.applyPublicationFilter === 'function') {
            window.applyPublicationFilter(activePubs);
        }
    } finally {
        window.facetReapplyDepth--;
    }
    if (!window.facetReapplyDepth) {
        // Rows settle first, so the column pass sees the final visible rows.
        reconcileFacetVisibility();
        window.updateCriticColumnVisibility?.();
        reconcileFacetVisibility();
    }
}

window.applyPublicationFilter = applyPublicationFilter;
window.reapplyAllFacets = reapplyAllFacets;

// Initialize all filters
document.addEventListener('DOMContentLoaded', function () {
    initReviewCountFilter();
    initStarFilter();
    initResetButton();
    initFavoriteFilter();
});
