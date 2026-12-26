(function () {
  'use strict';

  function setupThemeToggle() {
    var btn = document.getElementById('theme-toggle');
    if (!btn) return;
    btn.addEventListener('click', function () {
      var current = document.documentElement.getAttribute('data-theme') || 'light';
      var next = current === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      try { localStorage.setItem('td-theme', next); } catch (e) {}
    });
  }

  /** Homepage archive search filter */
  function setupArchiveSearch() {
    var input = document.getElementById('archive-search');
    if (!input) return;
    var items = Array.prototype.slice.call(document.querySelectorAll('.digest-item'));
    input.addEventListener('input', function () {
      var q = input.value.trim().toLowerCase();
      items.forEach(function (item) {
        var text = item.textContent.toLowerCase();
        item.style.display = !q || text.indexOf(q) !== -1 ? '' : 'none';
      });
    });
  }

  /** Move Horizon summary blockquote into ElevenLabs-style dek under headline */
  function extractArticleDek() {
    var dek = document.getElementById('article-dek');
    var firstQuote = document.querySelector('.main-content.is-post > blockquote:first-of-type');
    if (!dek || !firstQuote) return;

    var raw = firstQuote.textContent.trim();
    var m = raw.match(/^From (\d+) items, (\d+) important content pieces were selected$/);
    dek.textContent = m
      ? '수집된 ' + m[1] + '건의 글로벌 테크·AI 소식 중 핵심 ' + m[2] + '건을 선별해 배경 맥락과 함께 정리했습니다.'
      : raw;
    firstQuote.classList.add('is-extracted');
  }

  /** Replace ⭐️ N/10 with compact score pill */
  function processScoreBadges() {
    var scoreRe = /⭐️\s*(\d+(?:\.\d+)?)\/10/;
    var targets = document.querySelectorAll('.main-content h2, .main-content h3, .main-content li');
    targets.forEach(function (el) {
      var m = el.innerHTML.match(scoreRe);
      if (!m) return;
      var score = parseFloat(m[1]);
      var tier = score >= 8.5 ? 'high' : score >= 7 ? 'good' : 'mid';
      el.innerHTML = el.innerHTML.replace(
        scoreRe,
        '<span class="score-badge" data-tier="' + tier + '">' + m[1] + '</span>'
      );
    });
  }

  /** Wrap each article section into a flat Quartz-style editorial story with top meta pill */
  function buildEditorialStories() {
    var main = document.querySelector('.main-content.is-post');
    if (!main) return;

    var anchors = Array.prototype.slice.call(main.querySelectorAll('a[id^="item-"]'));
    var tagCounts = {};
    var stories = [];

    anchors.forEach(function (anchor) {
      var startEl = anchor.parentElement && anchor.parentElement.tagName === 'P' && anchor.parentElement.children.length === 1
        ? anchor.parentElement
        : anchor;

      if (!startEl || startEl.parentElement !== main) return;

      var story = document.createElement('article');
      story.className = 'story-item';
      story.id = anchor.id;

      var nodes = [];
      var cursor = startEl.nextElementSibling;
      while (cursor) {
        var tag = cursor.tagName;
        if (tag === 'HR') {
          var hr = cursor;
          cursor = cursor.nextElementSibling;
          hr.remove();
          break;
        }
        if (tag === 'H2') break;
        if (cursor.querySelector && cursor.querySelector('a[id^="item-"]')) break;
        if (tag === 'A' && cursor.id && cursor.id.indexOf('item-') === 0) break;
        nodes.push(cursor);
        cursor = cursor.nextElementSibling;
      }

      if (nodes.length === 0) return;

      main.insertBefore(story, startEl);
      startEl.remove();
      nodes.forEach(function (n) { story.appendChild(n); });

      // Mark semantic paragraphs and extract source metadata into Quartz-style top pill
      var sourcePillText = '';
      var sourceDateText = '';
      var storyTags = [];

      story.querySelectorAll('p').forEach(function (p) {
        var text = p.textContent.trim();
        if (/^(Tags|태그|标签|الوسوم)\s*:/.test(text)) {
          p.classList.add('tag-line');
          // Strip stray ':' and ',' text nodes left by Markdown around <code> pills
          Array.prototype.slice.call(p.childNodes).forEach(function (node) {
            if (node.nodeType === 3) {
              node.remove();
            }
          });
          p.querySelectorAll('code').forEach(function (c) {
            var t = c.textContent.trim().replace(/^#/, '');
            if (t) {
              storyTags.push(t);
              tagCounts[t] = (tagCounts[t] || 0) + 1;
            }
          });
          return;
        }
        if (/^(rss|reddit|github|hackernews|hn|telegram|openbb|gdelt|google_news|twitter)\s*·/i.test(text)) {
          p.classList.add('source-line');
          var parts = text.split('·').map(function (s) { return s.trim(); });
          sourcePillText = parts[1] || parts[0] || '';
          sourceDateText = parts[2] || '';
          return;
        }
        if (/^「[^」]+」/.test(text)) {
          p.classList.add('context-block');
        }
      });

      story.setAttribute('data-tags', storyTags.join('|').toLowerCase());

      // Insert Quartz-style top metadata row (dark source pill + date) above <h3>
      var h3 = story.querySelector('h3');
      if (h3 && sourcePillText) {
        var meta = document.createElement('div');
        meta.className = 'story-meta-top';

        var pill = document.createElement('span');
        pill.className = 'source-pill';
        pill.textContent = sourcePillText;
        meta.appendChild(pill);

        if (sourceDateText) {
          var dateEl = document.createElement('span');
          dateEl.className = 'source-date';
          dateEl.textContent = sourceDateText;
          meta.appendChild(dateEl);
        }

        story.insertBefore(meta, h3);
      }

      stories.push(story);
    });

    // Build compact interactive tag filter + search bar (Claude Blog pattern)
    if (stories.length > 1) {
      var topTags = Object.keys(tagCounts)
        .sort(function (a, b) { return tagCounts[b] - tagCounts[a]; })
        .slice(0, 6);

      var toolbar = document.createElement('div');
      toolbar.className = 'post-toolbar';

      var chips = document.createElement('div');
      chips.className = 'tag-filter-row';

      var activeTag = 'all';
      var query = '';

      function applyFilter() {
        stories.forEach(function (st) {
          var tags = (st.getAttribute('data-tags') || '').split('|');
          var matchTag = activeTag === 'all' || tags.indexOf(activeTag.toLowerCase()) !== -1;
          var matchQ = !query || st.textContent.toLowerCase().indexOf(query) !== -1;
          st.classList.toggle('is-hidden', !(matchTag && matchQ));
        });
      }

      function addChip(label, val, active) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'filter-chip' + (active ? ' is-active' : '');
        b.textContent = label;
        b.setAttribute('data-val', val);
        b.addEventListener('click', function () {
          activeTag = val;
          chips.querySelectorAll('.filter-chip').forEach(function (el) {
            el.classList.toggle('is-active', el.getAttribute('data-val') === val);
          });
          applyFilter();
        });
        chips.appendChild(b);
      }

      addChip('전체', 'all', true);
      topTags.forEach(function (t) { addChip(t, t, false); });
      toolbar.appendChild(chips);

      var searchWrap = document.createElement('div');
      searchWrap.className = 'search-box';
      searchWrap.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>';
      var input = document.createElement('input');
      input.type = 'search';
      input.className = 'search-input';
      input.placeholder = '브리핑 내 검색...';
      input.addEventListener('input', function () {
        query = input.value.trim().toLowerCase();
        applyFilter();
      });
      searchWrap.appendChild(input);
      toolbar.appendChild(searchWrap);

      var firstH2 = main.querySelector('h2');
      if (firstH2) {
        main.insertBefore(toolbar, firstH2);
      } else {
        main.insertBefore(toolbar, stories[0]);
      }

      // Clicking any inline tag chip filters by that tag
      stories.forEach(function (st) {
        st.querySelectorAll('.tag-line code').forEach(function (codeEl) {
          codeEl.addEventListener('click', function () {
            var t = codeEl.textContent.trim().replace(/^#/, '');
            activeTag = t;
            chips.querySelectorAll('.filter-chip').forEach(function (el) {
              el.classList.toggle('is-active', el.getAttribute('data-val').toLowerCase() === t.toLowerCase());
            });
            applyFilter();
            toolbar.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
          });
        });
      });
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    setupThemeToggle();
    setupArchiveSearch();
    extractArticleDek();
    processScoreBadges();
    buildEditorialStories();
  });
})();
