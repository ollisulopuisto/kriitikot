import { describe, it, expect } from 'vitest';
import { setupDOM } from './test-helper';

const reviews = {
  'Kuin lammas': { C3: [{ rating_stars: 4, source_publication: 'KUTO' }] },
  'Kuinka lyödä': { C1: [{ rating_stars: 3, source_publication: 'EPISODI' }] },
  'Terä kuin': { C2: [{ rating_stars: 3, source_publication: 'TS' }] },
  'Muu elokuva': { C2: [{ rating_stars: 5, source_publication: 'TS' }] },
};
const pill = n => `<span class="rating-pill" data-publication="X"><span class="rating-stars">${'★'.repeat(n)}</span></span>`;
const row = (t, cells) => `<tr data-review-count="1"><td class="movie-col"><span class="movie-title-main">${t}</span></td>${cells.map(n => `<td class="rating-cell">${n ? pill(n) : ''}</td>`).join('')}</tr>`;
const crit = { C1: 1, C2: 2, C3: 3 };
const cards = Object.entries(reviews).map(([t, d]) => `<div class="movie-card" data-movie="${t}" data-review-count="1">${Object.entries(d).map(([c, rs]) => rs.map(r => `<div class="review-item" data-critic="${crit[c]}" data-publication="X"><span class="rating-stars">${'★'.repeat(r.rating_stars)}</span></div>`).join('')).join('')}</div>`).join('');
const html = `<div class="container"><script id="all-reviews-data" type="application/json">${JSON.stringify(reviews)}</script>
<input class="film-search"><input id="min-reviews-slider" value="1"><span id="min-reviews-value"></span><input id="star-filter-slider" value="1"><span id="star-filter-value"></span><button id="reset-filters-desktop"></button>
<div id="review-container-desktop"><table><thead><tr class="critic-row"><th class="movie-col">F</th>
${['C1','C2','C3'].map((c, i) => `<th class="rating-cell" data-critic-id="${i+1}"><div class="critic-name">${c}</div><div class="critic-media">X</div></th>`).join('')}</tr></thead>
<tbody>${row('Kuin lammas',[0,0,4])}${row('Kuinka lyödä',[3,0,0])}${row('Terä kuin',[0,3,0])}${row('Muu elokuva',[0,5,0])}</tbody></table></div>
<div class="mobile-cards">${cards}</div><div><button id="load-more-button">More</button></div></div>`;

const shown = () => [...document.querySelectorAll('tbody tr')].filter(r => r.style.display !== 'none').map(r => r.querySelector('.movie-title-main').textContent);
const cols = () => [...document.querySelectorAll('thead th.rating-cell')].filter(h => h.style.display !== 'none' && !h.classList.contains('filter-hidden')).map(h => h.querySelector('.critic-name').textContent);

describe('search + stars', () => {
  for (const order of ['search-then-stars', 'stars-then-search']) {
    it(order, async () => {
      setupDOM(html);
      const input = document.querySelector('.film-search');
      const search = async () => { input.value = 'kuin'; input.dispatchEvent(new Event('input', { bubbles: true })); await new Promise(r => setTimeout(r, 180)); };
      const stars = () => { document.getElementById('star-filter-slider').value = '4'; window.filterByStars(4); window.reapplyAllFacets(); };
      if (order === 'search-then-stars') { await search(); stars(); } else { stars(); await search(); }
      expect(shown()).toEqual(['Kuin lammas']);
      expect(cols()).toEqual(['C3']);
    });
  }
});
