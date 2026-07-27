# What the club needs to supply

The site is complete and publishable as it stands. This is the list of real
information that could not be verified while building it, plus where each piece
goes.

**Why things are missing.** The build environment could not reach
golfsongbird.com, so the existing page copy could not be read directly.
Everything factual on the new site came from search results and was
cross-checked. Anything that could not be confirmed was left as a marked gap
rather than guessed, because a wrong price or a wrong session date on a real
business does actual damage.

Every gap is marked in the source with an HTML comment beginning
`TODO for the club` or a boxed `RATES` / `PACKAGE TIERS` comment, so they are
easy to find in `_pages/`.

---

## Blocking. Do these before publishing.

### 1. The scorecard PDF

Copy the existing file from `golfsongbird.com/download/scorecard.pdf` into
`site/download/scorecard.pdf`.

The new site links to that exact path in four places. Once the file is there,
every scorecard link works and no other change is needed.

### 2. Green fees

**File:** `_pages/specials.html`

Five rate rows are built and currently read "Call" in the price slot. Replace
the text inside each `<span class="row__price">` with the real figure.

| Row | Needs |
| --- | --- |
| 18 holes with cart | weekday and weekend price |
| 18 holes walking | weekday and weekend price |
| 9 holes | price, and whether riding differs |
| Twilight | price, and the start time by month |
| Senior and junior | price and which days qualify |

Delete any row that does not apply. The layout holds at any number of rows.

Worth adding if they exist: league day rates, early bird, ladies day,
military and first responder rates, punch cards, gift certificate values.

### 3. Real photographs

**Folder:** `assets/img/`

The images currently in place are generated placeholders. They look
intentional rather than broken, but they are not the golf course.

Drop real photographs in using the **same filenames** and nothing in the HTML
needs to change. Then delete `tools/make_placeholders.py`.

| Filename | Size | Subject |
| --- | --- | --- |
| `hero-home.jpg` | 1920x1080 | the signature view, clubhouse or a wide fairway |
| `hero-about.jpg` | 1920x900 | clubhouse exterior |
| `hero-front.jpg` | 1920x900 | a front nine hole |
| `hero-back.jpg` | 1920x900 | a back nine hole, ideally the 10th or a pond |
| `hero-specials.jpg` | 1920x900 | carts, first tee, late afternoon |
| `hero-members.jpg` | 1920x900 | golfers on the course |
| `hero-leagues.jpg` | 1920x900 | a league evening |
| `hero-junior.jpg` | 1920x900 | juniors on the practice area |
| `hero-clinic.jpg` | 1920x900 | adults in a group lesson |
| `hero-tournaments.jpg` | 1920x900 | a scramble, groups gathered |
| `hero-outings.jpg` | 1920x900 | carts lined up for a shotgun start |
| `hero-packages.jpg` | 1920x900 | an outing meal |
| `hero-parties.jpg` | 1920x900 | banquet room set for a wedding |
| `hero-news.jpg` | 1920x900 | the course early morning |
| `hero-social.jpg` | 1920x900 | a good sunset shot |
| `hero-contact.jpg` | 1920x900 | clubhouse entrance |
| `feature-clubhouse.jpg` | 1000x750 | inside the Golfer's Bar & Grill |
| `feature-pavilion.jpg` | 1000x750 | the pavilion in use |
| `feature-junior.jpg` | 1000x750 | juniors putting |
| `cell-fees.jpg` | 900x700 | a green with the flag |
| `cell-junior.jpg` | 700x700 | a young golfer |

Heroes are cropped wide and the text sits along the bottom left, so keep the
important part of the picture right of centre or high in the frame.

Update the `hero_alt` line in the matching `_pages/` file to describe what the
new photograph actually shows.

---

## Important, but the site works without them

### 4. Social media links

**File:** `_pages/golfsongbird-index.html`

Three rows are built for Facebook, Instagram and X, each reading
"Link pending". The real profile URLs could not be verified, so none were
guessed. Add the real ones and delete any platform the club does not use.

### 5. Membership tiers

**File:** `_pages/members.html`

The page explains what a season pass is worth but lists no tiers, because the
structure and pricing could not be confirmed. Add one `.row` block per
membership with its real name and price.

### 6. Outing package tiers

**File:** `_pages/outings-packages.html`

The four components of a package are described accurately. The named packages
and per golfer prices need adding, again as `.row` blocks.

### 7. Programme dates and prices

| File | Needs |
| --- | --- |
| `_pages/junior.html` | dates and times for the 2 beginner and 4 intermediate sessions, and their prices. The Junior League price of $130.00 for 8 weeks is confirmed and already in place. |
| `_pages/clinic-index.html` | clinic dates, session count, times, price, instructor |
| `_pages/leagues-index.html` | the current league list: day, start time, and which have openings |
| `_pages/tournaments-index.html` | this season's event calendar with dates, formats and entry fees |
| `_pages/parties-index.html` | banquet room and pavilion capacities, rental rates, catering menu |

### 8. Club news posts

**File:** `_pages/news-index.html`

The page is built around three standing categories. Add real dated posts as
`.row` blocks. If the club posts often, this is the one page that would justify
moving to a small CMS later.

### 9. Confirm the booking provider

The "Book a Tee Time" button points at
`https://www.chronogolf.com/club/songbird-hills-golf-club`, which search
identified as a real booking page for the club. If tee times are actually taken
through a different provider, change `BOOKING_URL` at the top of `build.py` and
rebuild. It is one constant and it updates every button on the site.

### 10. Confirm the opening hours

`_pages/contact.html` shows "Daily, 6:30am to 9:00pm", which came from a
third-party listing rather than the club. It is marked as seasonal on the page.
Worth confirming, and worth splitting by month if the hours change through the
year.

### 11. Hole notes

**Files:** `_pages/front.html`, `_pages/back.html`

Par and yardage for all eighteen holes are confirmed and in place. If the old
site carried a written description per hole, paste each one into its `.hole`
block as a `<p class="hole__note">`.

Only blue tee yardages are shown per hole, because per hole white and red
figures could not be confirmed. The totals and ratings for all three tees are
correct and shown on the Back 9 page.

---

## What is confirmed and already on the site

So nobody spends time re-checking these:

- Address: W259 N8700 Highway 164, Hartland, WI 53029
- Golf Shop: 262-246-7050
- Email: info@GolfSongbird.com
- 18 holes, par 70, open to the public
- Opened 1992, designed by Hal Hoffman, a longtime Hartland resident
- Clubhouse completed 1996: Golf Shop, Golfer's Bar & Grill, year round banquet
  room, outdoor pavilion
- Blue 5,592 yds, rating 67.3, slope 113
- White 5,395 yds, rating 66.4, slope 111
- Red 5,110 yds, rating 65.1, slope 108
- Front nine par 35, 2,810 yds. Back nine par 35, 2,782 yds
- All eighteen holes, par and blue yardage
- Junior programme: 200+ juniors a season, 2 beginner sessions, 4 intermediate
  sessions, plus a Junior League
- Junior League: ages 12 to 17, $130.00 for 8 weeks, including golf, prize fee,
  lunch on the last day, and entry into a summer junior tournament
- Juniors enrolled in a programme get a discounted green fee after 12:00pm,
  Monday to Thursday, mid June through the end of August
- Leagues: minimum 12 golfers, at least 16 weeks, playing both nines and
  usually alternating weekly
- Terri Zeh, Club Manager. Vince Joaquin, Director of Golf
- Outings: fundraising, company and friends and family, with customisable
  options and food service out on the course
- Banquets: buffet meals, appetizers and a full service bar, breakfast through
  dinner
