(function () {
  'use strict';

  /** Light / Dark theme toggle */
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

  /** Replace ⭐️ N/10 with a modern tinted score pill */
  function processScoreBadges() {
    var scoreRe = /⭐️\s*(\d+(?:\.\d+)?)\/10/;
    var targets = document.querySelectorAll('.main-content h2, .main-content h3, .main-content li');
    targets.forEach(function (el) {
      var m = el.innerHTML.match(scoreRe);
      if (!m) return;
      var score = parseFloat(m[1]);
      var tier;
      if (score >= 9) tier = 'high';
      else if (score >= 7) tier = 'good';
      else if (score >= 5) tier = 'mid';
      else tier = 'low';
      el.innerHTML = el.innerHTML.replace(
        scoreRe,
        '<span class="score-badge" data-tier="' + tier + '">' + m[1] + '</span>'
      );
    });
  }

  /** Wrap each briefing item (anchor + h3 + paragraphs until next hr/h2/anchor) into a clean card */
  function wrapNewsCards() {
    var main = document.querySelector('.main-content.is-post');
    if (!main) return;

    var anchors = Array.prototype.slice.call(main.querySelectorAll('a[id^="item-"]'));
    anchors.forEach(function (anchor) {
      // Kramdown may wrap <a id="..."> inside a <p> tag
      var startEl = anchor.parentElement && anchor.parentElement.tagName === 'P' && anchor.parentElement.children.length === 1
        ? anchor.parentElement
        : anchor;

      if (!startEl || startEl.parentElement !== main) return;

      var card = document.createElement('article');
      card.className = 'news-card';
      card.id = anchor.id;

      var nodes = [];
      var cursor = startEl.nextElementSibling;
      while (cursor) {
        var tag = cursor.tagName;
        if (tag === 'HR') {
          var hrToRemove = cursor;
          cursor = cursor.nextElementSibling;
          hrToRemove.remove();
          break;
        }
        if (tag === 'H2') break;
        if (cursor.querySelector && cursor.querySelector('a[id^="item-"]')) break;
        if (tag === 'A' && cursor.id && cursor.id.indexOf('item-') === 0) break;
        nodes.push(cursor);
        cursor = cursor.nextElementSibling;
      }

      if (nodes.length === 0) return;

      main.insertBefore(card, startEl);
      startEl.remove();
      nodes.forEach(function (n) {
        card.appendChild(n);
      });
    });
  }

  /** Add semantic classes to source lines, context blocks, and tag lines */
  function markSemanticElements() {
    var paragraphs = document.querySelectorAll('.main-content p');
    paragraphs.forEach(function (p) {
      var text = p.textContent.trim();

      if (/^(Tags|태그|标签|الوسوم)\s*:/.test(text)) {
        p.classList.add('tag-line');
        return;
      }

      if (/^(rss|reddit|github|hackernews|hn|telegram|openbb|gdelt|google_news|twitter)\s*·/i.test(text)) {
        p.classList.add('source-line');
        return;
      }

      if (/^「[^」]+」/.test(text)) {
        p.classList.add('context-block');
      }
    });

    // Localize the default Horizon English summary callout cleanly if present
    var firstQuote = document.querySelector('.main-content.is-post > blockquote:first-of-type p');
    if (firstQuote) {
      var m = firstQuote.textContent.trim().match(/^From (\d+) items, (\d+) important content pieces were selected$/);
      if (m) {
        firstQuote.textContent = '총 ' + m[1] + '건의 소식 중 핵심 ' + m[2] + '건을 엄선했습니다.';
      }
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    setupThemeToggle();
    wrapNewsCards();
    processScoreBadges();
    markSemanticElements();
  });
})();
