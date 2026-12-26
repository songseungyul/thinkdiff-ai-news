<div align="center">
<h1>🌅 ThinkDiff AI News</h1>

<p><strong>AI가 매일 선별하고 맥락까지 보강하는 나만의 테크·AI·금융 데일리 브리핑</strong></p>

[![Live Briefing](https://img.shields.io/badge/Live%20Site-ThinkDiff%20AI%20News-e0652e?style=for-the-badge)](https://songseungyul.github.io/thinkdiff-ai-news/)
[![RSS Feed](https://img.shields.io/badge/RSS-Korean%20Feed-f97316?style=for-the-badge&logo=rss&logoColor=white)](https://songseungyul.github.io/thinkdiff-ai-news/feed-ko.xml)
[![Deploy Docs](https://img.shields.io/github/actions/workflow/status/songseungyul/thinkdiff-ai-news/deploy-docs.yml?branch=main&label=Pages%20Deploy&style=for-the-badge&logo=githubactions&logoColor=white)](https://github.com/songseungyul/thinkdiff-ai-news/actions/workflows/deploy-docs.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=for-the-badge)](LICENSE)

</div>

---

## 📌 소개

**ThinkDiff AI News**는 매일 쏟아지는 기술·개발·보안·시스템·금융 소식을 자동으로 수집하고, 로컬 LLM(`Ollama`)으로 **0~10점 채점 → 중복 병합 → 배경 맥락 보강 → 한국어 요약**까지 수행해 정적 웹사이트(GitHub Pages)로 발행하는 개인용 AI 뉴스 레이더입니다.

- **🌐 데일리 브리핑 보기**: https://songseungyul.github.io/thinkdiff-ai-news/
- **📡 한국어 RSS 구독**: https://songseungyul.github.io/thinkdiff-ai-news/feed-ko.xml

---

## 🎯 큐레이션 분야

| 분야 | 주요 소스 |
|---|---|
| **의료 AI · 헬스케어** | 데일리메디, 청년의사, 메디게이트뉴스, 국내 의료 AI 뉴스, STAT Health Tech |
| **AI 활용 · 바이브코딩** | YouTube(바이브코딩·클로드 코드·AI 영상/PPT), AI News(X/Twitter AI 요약 · smol.ai), The Rundown AI, Ben's Bites, Latent Space |
| **AI / LLM / 에이전트** | Simon Willison, vLLM Blog, GitHub 릴리스(`vllm`), Hacker News |
| **개발 도구 / 오픈소스** | GitHub Trending Daily, GitHub 릴리스(`uv`), GeekNews |
| **웹 / 소프트웨어 엔지니어링** | Sean Goedecke, Hacker News, GeekNews |
| **시스템 / 인프라** | LWN.net, Brendan Gregg |
| **보안 / 프라이버시** | Krebs on Security |
| **금융 / 빅테크 시장** | CNBC Finance |

> 각 항목은 프로필별 루브릭(`profiles/`)으로 채점·필터링되며, 분야별 쿼터 밸런싱(`max_items`)을 거쳐 균형 잡힌 일일 브리핑으로 구성됩니다.

---

## ⚙️ 운영 아키텍처

```text
[로컬 PC (Horizon CLI)]
   ├─ 다중 소스 수집 (RSS · Hacker News · GitHub 등)
   ├─ 로컬 네트워크 Ollama (Gemma4-12b)로 채점 · 중복 제거 · 맥락 보강 · 한국어 요약
   └─ docs/_posts/YYYY-MM-DD-summary-ko.md 생성
            │
            ▼ (git push origin main)
[GitHub Actions (deploy-docs.yml)]
            │
            ▼ (Jekyll 자동 빌드 & gh-pages 배포)
🌐 https://songseungyul.github.io/thinkdiff-ai-news/
```

- **인프라 & LLM 비용**: 로컬 Ollama + GitHub Pages 조합으로 **\$0 운영**
- **민감 정보 보호**: `data/config.json`, `.env`, 로컬 로그 및 상태 파일은 `.gitignore`로 제외되어 저장소에 올라가지 않습니다.

---

## 🚀 로컬 실행 및 일일 발행

### 1. 의존성 설치
```bash
uv sync
```

### 2. 설정 준비
`data/config.example.json`을 참고해 로컬 `data/config.json`을 구성합니다. (`data/config.json`은 Git 추적에서 제외됩니다.)

### 3. 브리핑 생성 및 GitHub Pages 자동 발행 (원클릭)
```powershell
.\scripts\publish_daily.ps1
```
- 최근 24시간 소식 수집 → 한국어 브리핑 생성 → `docs/_posts/` 자동 커밋 & 푸시 → GitHub Pages 자동 갱신
- 시간 범위 변경 예시: `.\scripts\publish_daily.ps1 -Hours 48`
- 로컬 생성만 실행(푸시 제외): `uv run horizon --hours 24`

---

## 🙏 크레딧 및 라이선스

이 프로젝트는 오픈소스 [**Thysrael/Horizon**](https://github.com/Thysrael/Horizon)을 기반으로 개인화·한국어화하여 운영하고 있습니다.  
원본 프로젝트와 동일하게 [MIT License](LICENSE)를 따릅니다.
