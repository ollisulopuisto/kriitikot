"""Muropaketti-scraper elokuva-arvosteluille."""
from .base import BaseScraper, Review
import re


class MuropakettiScraper(BaseScraper):
    """Scraper Muropaketti.com elokuva-arvosteluille.
    
    Muropaketti julkaisee elokuva-arvosteluja osoitteessa:
    https://muropaketti.com/kategoria/elokuvat/elokuva-arvostelut/
    
    Arvosana on kuvassa alt-tekstinä muodossa "Arvosana: X/5"
    """
    
    def __init__(self):
        super().__init__(publication_name="Muropaketti")
    
    def exclusion_reason(self, html_content: str) -> str | None:
        """Explicit article series tags or a series subject in the lead mark non-films.

        Category paths are not evidence: this site files TV beside movies.
        Incidental prose mentions and unidentified/broken pages still fail.
        """
        return self._exclusion_reason_from_soup(self.get_soup(html_content))

    def _exclusion_reason_from_soup(self, soup) -> str | None:
        article = soup.select_one('article.content__wrapper')
        if not article or self._extract_title(article):
            return None  # A film-facts block conflicts with excluding a movie.
        tags = article.select('.content__tag-list .content__tag-list_item a')
        if any(tag.get_text(' ', strip=True).casefold() == 'sarjat' for tag in tags):
            return 'tv_series_review'
        headline = article.find('h1')
        lead = article.select_one('.content__excerpt')
        if not headline or not lead:
            return None
        text = self.clean_text(lead.get_text(' ', strip=True)) or ''
        subject = re.match(r'^(.{2,100}?)\s+[-–]?(?:tv-sarja|minisarja|televisiosarja)\b', text, re.IGNORECASE)
        if not subject:
            return None
        title = subject.group(1).strip().casefold()
        heading = (self.clean_text(headline.get_text(' ', strip=True)) or '').casefold()
        if title in heading:
            return 'tv_series_review'
        return None

    def parse_html(self, html_content: str, source_url: str = None) -> Review:
        """Parsitaan Muropaketin elokuva-arvostelu.
        
        Args:
            html_content: HTML-sisältö merkkijonona
            source_url: Arvostelun URL (valinnainen)
            
        Returns:
            Review-olio
        """
        if source_url and not self._is_movie_review_url(source_url):
            # Muropaketti arvostelee myös pelejä, laitteita ja muuta,
            # esim. /pelit/peliarvostelut/..., eivätkä ne ole elokuvia.
            return None
        
        return self._review_from_soup(self.get_soup(html_content), source_url)

    def parse_discovered_candidate(self, html_content: str, source_url: str) -> tuple[str | None, Review | None]:
        """Classify and parse a discovery candidate using a single HTML tree."""
        soup = self.get_soup(html_content)
        reason = self._exclusion_reason_from_soup(soup)
        if reason or (source_url and not self._is_movie_review_url(source_url)):
            return reason, None
        return None, self._review_from_soup(soup, source_url)

    def _review_from_soup(self, soup, source_url: str | None) -> Review | None:
        movie_title = self._extract_title(soup)
        critic_name = self._extract_critic(soup)
        rating_stars = self._extract_rating(soup)
        review_text = self._extract_text(soup)
        
        if not movie_title:
            return None

        return Review(
            movie_title=movie_title,
            critic_name=critic_name,
            rating_stars=rating_stars,
            review_text=review_text,
            source_url=source_url,
            source_publication=self.publication_name
        )
    
    @staticmethod
    def _is_movie_review_url(source_url: str) -> bool:
        """Kertoo osoittaako URL Muropaketin elokuvaosioon."""
        return '/elokuvat/' in source_url

    def _extract_title(self, soup):
        """Etsi elokuvan nimi leipätekstistä.
        
        Elokuvan nimi on kappaleessa joka sisältää "Ensi-ilta:" ja muita tietoja.
        Nimi on tekstissä ennen "Ensi-ilta:" merkkijonoa.
        """
        # Etsi kaikki p-tagit
        paragraphs = soup.find_all('p')
        
        for p in paragraphs:
            text = p.get_text()
            # Etsi kappale jossa on "Ensi-ilta"
            if 'Ensi-ilta' in text:
                # Elokuvan nimi on ennen "Ensi-ilta:" tai "Ensi-ilta" tekstiä
                
                # 1. Kokeile löytää <strong> tagi kappaleen sisältä
                strong = p.find('strong')
                if strong:
                    title = strong.get_text().strip()
                else:
                    # 2. Fallback: splitataan tekstistä
                    # Käytään regexiä tai splitataan varovasti
                    if 'Ensi-ilta:' in text:
                        title = text.split('Ensi-ilta:', 1)[0].strip()
                    else:
                        title = text.split('Ensi-ilta', 1)[0].strip()

                if title:
                    # Poista mahdolliset kaksoispisteet lopusta
                    title = title.rstrip(':').strip()
                    
                    # Normalisoi isoista kirjaimista title caseen
                    # Jos nimi on kokonaan isoilla (sallien välimerkit ja numerot)
                    # Tai jos se on hyvin pitkä ja isoilla
                    if title.isupper() or (len(title) > 0 and title.replace(':', '').replace('-', '').replace(' ', '').isupper()):
                        # Muunna Title Caseen, mutta yritä säilyttää jotain järkeä
                        # Yksinkertainen title() toimii useimmiten tarpeeksi hyvin
                        title = title.title()
                        
                        # Korjaa pienet sanat jos tarpeen, mutta title() on hyvä alku
                        # Esim "Veitset Esiin" -> "Veitset esiin" olisi parempi suomeksi, 
                        # mutta geneerinen ratkaisu on vaikea. 
                        # "Wake Up Dead Man: Veitset Esiin -Mysteeri" on OK.
                    
                    return title
        
        return None

    def _extract_critic(self, soup):
        """Etsi kriitikon nimi meta-tagista."""
        author_meta = soup.find('meta', {'name': 'author'})
        if author_meta:
            return author_meta.get('content')
        return None
    
    def _extract_rating(self, soup):
        """Etsi tähtimäärä kuvan alt-tekstistä tai tiedostonimestä.
        
        Arvosana voi olla kahdessa muodossa:
        1. Kuvan alt-teksti: "Arvosana: X/5"
        2. Kuvan src/data-src tiedostonimi: "elokuva-arvostelu-tahdet-X.png"
           missä X voi olla: 05, 2, 25, 3, 35, 4, 45, 5
        """
        # Etsi kaikki kuvat
        images = soup.find_all('img')
        
        for img in images:
            # 1. Tarkista alt-teksti: joko "Arvosana: X/5" tai paljas "X/5".
            # Alt-teksti kertoo toimituksen arvosanan ja voittaa tiedostonimen.
            alt_text = img.get('alt', '').strip()
            match = (re.search(r'arvosana[:\s]+(\d+)/5', alt_text, re.IGNORECASE) or
                     re.fullmatch(r'(\d)/5', alt_text))
            if match:
                rating = int(match.group(1))
                if 1 <= rating <= 5:
                    return rating
            
            # 2. Tarkista tiedostonimi (src tai data-src)
            for attr in ['src', 'data-src']:
                src = img.get(attr, '')
                if 'arvostelu-tahdet' in src or 'elokuva-arvostelu-tahdet' in src:
                    # Etsi numero tiedostonimestä: tahdet-X.png
                    match = re.search(r'tahdet-(\d+(?:\d)?)', src)
                    if match:
                        rating_str = match.group(1)
                        # Muunna: 05 -> 0.5, 2 -> 2, 25 -> 2.5, 3 -> 3, jne.
                        # Poikkeus: tahdet-0.png on sivuston yhden tähden
                        # kuvatiedosto (tahdet-1.png ei ole olemassa ja
                        # tahdet-0.png nayttaa yhden taydetyn tähden).
                        if rating_str == '0':
                            rating = 1
                        elif len(rating_str) == 1:
                            # Kokonaisluku: 2, 3, 4, 5
                            rating = int(rating_str)
                        elif len(rating_str) == 2:
                            # Puolikkaat: 05 -> 0.5, 25 -> 2.5, 35 -> 3.5, 45 -> 4.5
                            rating = int(rating_str[0]) + 0.5
                        
                        # Pyöristä kokonaisluvuksi (0.5 -> 1, 2.5 -> 3, jne.)
                        rating = round(rating)
                        
                        if 1 <= rating <= 5:
                            return rating
        
        return None
    
    def _extract_text(self, soup):
        """Etsi arvostelun leipäteksti.
        
        Teksti on artikkelin sisällä olevissa p-tageissa.
        """
        # Etsi entry-content tai vastaava div
        content_div = soup.find('div', class_=lambda x: x and 'entry-content' in str(x))
        
        if not content_div:
            # Fallback: etsi kaikki p-tagit
            content_div = soup
        
        paragraphs = content_div.find_all('p')
        text_parts = []
        
        for p in paragraphs:
            text = p.get_text(strip=True)
            # Ohita lyhyet kappaleet ja mainoslinkit
            if len(text) > 30 and not text.startswith('Lue myös'):
                text_parts.append(text)
        
        return ' '.join(text_parts) if text_parts else None
