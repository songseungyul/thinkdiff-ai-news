---
layout: default
title: ThinkDiff AI News
is_home: true
---

{% assign ko_posts = site.posts | where: "lang", "ko" %}
{% assign latest = ko_posts | first %}

<section class="editorial-head">
  <div>
    <p class="editorial-kicker">Daily AI Briefing</p>
    <p class="editorial-desc">{{ site.description }}</p>
    {% if latest %}
    <a class="primary-btn" href="{{ latest.url | relative_url }}">
      최신 브리핑 읽기
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
    </a>
    {% endif %}
  </div>

  <div class="topic-directory" aria-label="큐레이션 분야">
    <a class="topic-row" href="{% if latest %}{{ latest.url | relative_url }}{% else %}#archive{% endif %}">
      <span>AI · LLM · Agents <span class="topic-arrow">→</span></span>
      <span class="topic-row-meta">vLLM · Simon Willison · HN</span>
    </a>
    <a class="topic-row" href="{% if latest %}{{ latest.url | relative_url }}{% else %}#archive{% endif %}">
      <span>Open Source & DevTools <span class="topic-arrow">→</span></span>
      <span class="topic-row-meta">GitHub Trending · GeekNews</span>
    </a>
    <a class="topic-row" href="{% if latest %}{{ latest.url | relative_url }}{% else %}#archive{% endif %}">
      <span>Systems & Security <span class="topic-arrow">→</span></span>
      <span class="topic-row-meta">LWN · Krebs · Brendan Gregg</span>
    </a>
    <a class="topic-row" href="{% if latest %}{{ latest.url | relative_url }}{% else %}#archive{% endif %}">
      <span>Markets & Tech Finance <span class="topic-arrow">→</span></span>
      <span class="topic-row-meta">CNBC Finance</span>
    </a>
  </div>
</section>

<section id="archive">
  <div class="archive-bar">
    <h2 class="archive-label">브리핑 아카이브<span class="archive-count">{{ ko_posts | size }}</span></h2>
    <div class="search-box">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
      <input id="archive-search" class="search-input" type="search" placeholder="날짜 또는 키워드 검색...">
    </div>
  </div>

  <ul class="digest-list">
    {% for post in ko_posts limit:30 %}
      <li class="digest-item">
        <a class="digest-row" href="{{ post.url | relative_url }}">
          <span class="digest-date">{{ post.date | date: "%Y.%m.%d" }}</span>
          <span class="digest-main">
            <span class="digest-title">{{ post.date | date: "%Y년 %m월 %d일" }} 데일리 테크·AI 브리핑</span>
          </span>
          <span class="digest-pill">KO</span>
        </a>
      </li>
    {% else %}
      <li class="digest-item">
        <div class="digest-row">
          <span class="digest-date">—</span>
          <span class="digest-main"><span class="digest-title">아직 생성된 브리핑이 없습니다.</span></span>
        </div>
      </li>
    {% endfor %}
  </ul>
</section>
