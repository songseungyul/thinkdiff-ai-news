---
layout: default
title: ThinkDiff AI News
is_home: true
---

{% assign ko_posts = site.posts | where: "lang", "ko" %}
{% assign latest = ko_posts | first %}
{% assign finance_anchor = 'id="item-finance-news-1"' %}
{% assign has_finance = false %}
{% if latest.content contains finance_anchor %}{% assign has_finance = true %}{% endif %}
{% assign developer_anchor = 'id="item-developer-path-1"' %}
{% assign has_developer = false %}
{% if latest.content contains developer_anchor %}{% assign has_developer = true %}{% endif %}

<section class="home-masthead">
  <div class="home-intro-row">
    <div>
      <p class="editorial-kicker">매일 읽는 병원 IT · AI 소식</p>
      <p class="home-subtitle">{{ site.description }}</p>
    </div>
    {% if latest %}
    <a class="primary-btn" href="{{ latest.url | relative_url }}">
      최신 브리핑 읽기
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
    </a>
    {% endif %}
  </div>

  <div class="domain-grid" aria-label="큐레이션 분야 바로가기">
    <a class="domain-tile is-featured" href="{% if latest %}{{ latest.url | relative_url }}#item-medical-ai-1{% else %}#archive{% endif %}">
      <div class="domain-tile-top">
        <span class="domain-icon is-med" aria-hidden="true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 2a2 2 0 0 0-2 2v5H4a2 2 0 0 0-2 2v2c0 1.1.9 2 2 2h5v5c0 1.1.9 2 2 2h2a2 2 0 0 0 2-2v-5h5a2 2 0 0 0 2-2v-2a2 2 0 0 0-2-2h-5V4a2 2 0 0 0-2-2h-2z"/></svg>
        </span>
        <span class="domain-badge">병원</span>
      </div>
      <span class="domain-name">병원 IT · 의료 AI</span>
      <span class="domain-sources">병원 전산 · 보안 · 의료 AI · 제도</span>
    </a>

    <a class="domain-tile is-practical" href="{% if latest %}{{ latest.url | relative_url }}#item-ai-practical-1{% else %}#archive{% endif %}">
      <div class="domain-tile-top">
        <span class="domain-icon is-prac" aria-hidden="true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
        </span>
      </div>
      <span class="domain-name">AI 활용 · 바이브코딩</span>
      <span class="domain-sources">YouTube · X 요약 · 영상/PPT · 스킬</span>
    </a>

    <a class="domain-tile" href="{% if has_developer %}{{ latest.url | relative_url }}#item-developer-path-1{% else %}#archive{% endif %}">
      <div class="domain-tile-top">
        <span class="domain-icon" aria-hidden="true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>
        </span>
        <span class="domain-badge">신규</span>
      </div>
      <span class="domain-name">개발자의 길 · AI 시대</span>
      <span class="domain-sources">{% if has_developer or latest == nil %}요즘IT · LeadDev · Kent Beck{% else %}선정된 기사 없음{% endif %}</span>
    </a>

    <a class="domain-tile" href="{% if latest %}{{ latest.url | relative_url }}#item-tech-news-1{% else %}#archive{% endif %}">
      <div class="domain-tile-top">
        <span class="domain-icon" aria-hidden="true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>
        </span>
      </div>
      <span class="domain-name">AI · 개발 · 오픈소스</span>
      <span class="domain-sources">vLLM · GitHub · GeekNews · HN</span>
    </a>

    <a class="domain-tile" href="{% if latest %}{{ latest.url | relative_url }}#item-tech-news-1{% else %}#archive{% endif %}">
      <div class="domain-tile-top">
        <span class="domain-icon" aria-hidden="true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
        </span>
      </div>
      <span class="domain-name">시스템 · 보안</span>
      <span class="domain-sources">LWN · Krebs · Brendan Gregg</span>
    </a>

    <a class="domain-tile" href="{% if has_finance %}{{ latest.url | relative_url }}#item-finance-news-1{% else %}#archive{% endif %}">
      <div class="domain-tile-top">
        <span class="domain-icon" aria-hidden="true">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></svg>
        </span>
      </div>
      <span class="domain-name">금융 · 빅테크</span>
      <span class="domain-sources">{% if has_finance or latest == nil %}CNBC Finance{% else %}선정된 기사 없음{% endif %}</span>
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
            <span class="digest-title">{{ post.date | date: "%Y년 %m월 %d일" }} 데일리 병원 IT · 바이브코딩 · 테크 브리핑</span>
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
