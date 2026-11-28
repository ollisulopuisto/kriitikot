import { describe, it, expect } from 'vitest';
import { setupDOM } from './test-helper';

// title -> [critic index, publication, stars]
const data = {
  'Kuin lammas': [[3, 'KUTO', 4]],
  'Kuinka lyödä': [[1, 'EPISODI', 4], [2, 'TS', 2]],
  'Terä kuin': [[2, 'TS', 4]],
  'Muu elokuva': [[1, 'EPISODI', 5]],
};
const pubOf = { 1: 'EPISODI', 2: 'TS', 3: 'KUTO' };
const grouped = Object.fromEntries(Object.entries(data).map(([t, rs]) => [t, Object.fromEntries(rs.map(([c, p, n]) => ['C' + c, [{ rating_stars: n, source_publication: p }]]))]));
const pill = (p, n) => `<span class="rating-pill" data-publication="${p}"><span class="rating-stars">${'★'.repeat(n)}</span></span>`;
const rows = Object.entries(data).map(([t, rs]) => `<tr data-review-count="${rs.length}"><td class="movie-col"><span class="movie-title-main">${t}</span></td>${[1, 2, 3].map(c => { const r = rs.find(x => x[0] === c); return `<td class="rating-cell">${r ? pill(r[1], r[2]) : ''}</td>`; }).join('')}</tr>`).join('');
const cards = Object.entries(data).map(([t, rs]) => `<div class="movie-card" data-movie="${t}" data-review-count="${rs.length}">${rs.map(([c, p, n]) => `<div class="review-item" data-critic="${c}" data-publication="${p}"><span class="review-media">${p}</span><span class="rating-stars">${'★'.repeat(n)}</span></div>`).join('')}</div>`).join('');
const html = `<div class="container"><script id="all-reviews-data" type="application/json">${JSON.stringify(grouped)}</script>
<input class="film-search"><input id="min-reviews-slider" value="1"><span id="min-reviews-value"></span><input id="star-filter-slider" value="1"><span id="star-filter-value"></span><button id="reset-filters-desktop"></button>
<button class="media-filter-btn filter-publication" data-publication="TS"></button><button class="media-filter-btn filter-publication" data-publication="EPISODI"></button>
<div id="review-container-desktop"><table><thead><tr class="critic-row"><th class="movie-col">F</th>
${[1, 2, 3].map(i => `<th class="rating-cell" data-critic-id="${i}"><div class="critic-name">C${i}</div><div class="critic-media">${pubOf[i]}</div></th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>
<div class="mobile-cards">${cards}</div><div><button id="load-more-button">More</button></div></div>`;

const shown = () => [...document.querySelectorAll('tbody tr')].filter(r => r.style.display !== 'none').map(r => r.querySelector('.movie-title-main').textContent);
const cols = () => [...document.querySelectorAll('thead th.rating-cell')].filter(h => h.style.display !== 'none' && !h.classList.contains('filter-hidden')).map(h => h.querySelector('.critic-name').textContent).sort();
const wait = () => new Promise(r => setTimeout(r, 180));

async function run(steps, { pub, stars }) {
  setupDOM(html);
  const input = document.querySelector('.film-search');
  const search = async () => { input.value = 'kuin'; input.dispatchEvent(new Event('input', { bubbles: true })); await wait(); };
  const setPub = () => { document.querySelector(`[data-publication="${pub}"]`).click(); };
  const setStars = () => { document.getElementById('star-filter-slider').value = String(stars); window.filterByStars(stars); window.reapplyAllFacets(); };
  for (const s of steps) await { search, pub: async () => setPub(), stars: async () => setStars() }[s]();
}

describe('search + publication + stars hide empty columns', () => {
  const orders = [['search', 'pub'], ['pub', 'search'], ['search', 'pub', 'stars'], ['stars', 'pub', 'search'], ['pub', 'stars', 'search']];
  for (const steps of orders) {
    it(steps.join(' > ') + ' (TS)', async () => {
      await run(steps, { pub: 'TS', stars: 4 });
      const withStars = steps.includes('stars');
      expect(shown()).toEqual(withStars ? ['Terä kuin'] : ['Kuinka lyödä', 'Terä kuin']);
      expect(cols()).toEqual(['C2']);
    });
  }
  it('EPISODI hides the TS column even though the shown row has a TS review', async () => {
    await run(['search', 'pub'], { pub: 'EPISODI' });
    expect(shown()).toEqual(['Kuinka lyödä']);
    expect(cols()).toEqual(['C1']);
  });

  it('columns come back when the publication filter, stars and search are cleared', async () => {
    await run(['search', 'pub', 'stars'], { pub: 'TS', stars: 4 });
    expect(cols()).toEqual(['C2']);
    document.querySelector('[data-publication="TS"]').click();
    expect(cols()).toEqual(['C1', 'C2', 'C3']);
    document.getElementById('star-filter-slider').value = '1';
    window.filterByStars(1);
    window.reapplyAllFacets();
    expect(shown()).toEqual(['Kuin lammas', 'Kuinka lyödä', 'Terä kuin']);
    const input = document.querySelector('.film-search');
    input.value = '';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    await wait();
    expect(shown()).toHaveLength(4);
    expect(cols()).toEqual(['C1', 'C2', 'C3']);
  });

  it('min reviews combines with search', async () => {
    await run(['search'], {});
    document.getElementById('min-reviews-slider').value = '2';
    window.filterByReviewCount(2);
    window.reapplyAllFacets();
    expect(shown()).toEqual(['Kuinka lyödä']);
    expect(cols()).toEqual(['C1', 'C2']);
  });

  it('favourites combine with search', async () => {
    await run(['search'], {});
    window.isFavoritesFilterActive = () => true;
    window.isFavoriteCritic = id => String(id) === '3';
    window.reapplyAllFacets();
    expect(shown()).toEqual(['Kuin lammas']);
    expect(cols()).toEqual(['C3']);
  });
});
