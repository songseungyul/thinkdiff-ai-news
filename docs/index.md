---
layout: default
title: ThinkDiff AI News
is_home: true
---

{% assign ko_posts = site.posts | where: "lang", "ko" %}

<div class="section-head">
  <h2 class="section-label">최근 데일리 브리핑</h2>
  <span class="section-count">총 {{ ko_posts | size }}건</span>
</div>

<ul class="digest-list">
  {% for post in ko_posts limit:30 %}
    <li class="digest-item">
      <a class="digest-card" href="{{ post.url | relative_url }}">
        <div class="digest-card-left">
          <span class="digest-date">{{ post.date | date: "%Y.%m.%d" }}</span>
          <span class="digest-title">{{ post.date | date: "%Y년 %m월 %d일" }} 테크·AI 데일리 브리핑</span>
        </div>
        <svg class="digest-arrow" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
      </a>
    </li>
  {% else %}
    <li class="digest-item">
      <div class="digest-card">
        <span class="digest-title">아직 생성된 브리핑이 없습니다.</span>
      </div>
    </li>
  {% endfor %}
</ul>
