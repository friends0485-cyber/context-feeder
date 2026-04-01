# 🍀 Context Feeder

**Claude Code한테 까먹지 않는 기억을 줍니다.**

[Claude Code](https://docs.anthropic.com/en/docs/claude-code)를 위한 경량 컨텍스트 자동 주입 엔진입니다. 키워드 매칭 + 태그 랭킹 + 쉘 스크립트로 작동합니다. 벡터DB 없음. 임베딩 없음. 클라우드 API 없음. JSON 태그 + hooks만으로 동작합니다.

---

## 왜 필요한가?

Claude Code는 세션 시작 시 `CLAUDE.md`를 읽습니다. 하지만 Vercel 연구에 따르면 **skills 기반 검색은 56%의 경우에서 건너뛰어졌습니다.** 모델이 관련성을 판단하는데, 자주 틀립니다.

Context Feeder는 묻지 않습니다. **그냥 주입합니다.**

메시지를 보낼 때마다 엔진이 태그 DB에서 키워드를 매칭하고, 해당 컨텍스트를 Claude 윈도우에 강제로 넣습니다. 건너뛰기 없음. 까먹기 없음. 100% 전달.

---

## 작동 원리

```
사용자 메시지
  │
  ▼
┌─────────────────────────────────────────────────┐
│  prompt_handler.sh (오케스트레이터)                │
│                                                  │
│  1단계: 파서 ─── 키워드 매칭 ──► tags.json        │
│  2단계: 카운터 ── 카운트+랭킹 ──► best/normal     │
│  3단계: 인젝터 ─ 랭킹 확인 ───► stdout 출력       │
│                                                  │
│  stdout → Claude Code 컨텍스트 (강제 주입)         │
└─────────────────────────────────────────────────┘
```

**3단 체인:**

| 단계 | 파일 | 역할 |
|------|------|------|
| 파서 | `tag_search.py` | 메시지에서 키워드 검색, 매칭되는 컨텍스트 파일 찾기 |
| 카운터 | `counter.py` | 태그별 호출 횟수 추적, 랭킹 부여 (best/normal/worst) |
| 인젝터 | `tag_injector.sh` | 랭킹 임계값 확인, 파일 읽기, Claude 컨텍스트로 출력 |

**랭킹 시스템:**

| 랭킹 | 임계값 | 의미 |
|------|--------|------|
| **best** | 1회 매칭 시 주입 | 자주 쓰임 — 즉시 주입 |
| **normal** | 2회 매칭 시 주입 | 보통 — 두 번째에 주입 |
| **worst** | 3회 매칭 시 주입 | 안 쓰임 — 3번째에 주입, 30일 미사용 시 자동 삭제 |

---

## 빠른 시작

### 1. 클론

```bash
git clone https://github.com/friends0485-cyber/context-feeder.git
```

### 2. 컨텍스트 파일 작성

`contexts/`에 `.toml` 파일 생성:

```toml
# contexts/my-rules.toml

[rule_001]
title = "API 에러 처리"
tags = ["error", "catch", "try", "에러", "예외처리"]
content = '''
모든 API 엔드포인트 필수사항:
- async 핸들러에 에러 미들웨어 래핑
- 구조화된 에러 응답 { error: string, code: number }
- 요청 컨텍스트와 함께 에러 로깅
- 클라이언트에 스택 트레이스 노출 금지
'''
```

### 3. 키워드 등록

`config/tags.json` 편집:

```json
{
  "base_path": ".",
  "categories": {
    "my_project": {
      "root": "contexts",
      "files": ["my-rules.toml"],
      "keywords": {
        "rule_001": ["error", "catch", "try", "에러", "예외처리"]
      },
      "tag_to_file": {
        "rule_001": "my-rules.toml"
      }
    }
  }
}
```

> **팁:** 스캐너(`python engine/scanner.py`)를 사용하면 toml 파일에서 tags.json을 자동 생성합니다.

### 4. Claude Code hooks 연결

`.claude/settings.json`에 hook 설정 복사:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [{
          "type": "command",
          "command": "bash /path/to/context-feeder/engine/prompt_handler.sh"
        }]
      }
    ],
    "SessionStart": [
      {
        "matcher": "startup|compact|clear",
        "hooks": [{
          "type": "command",
          "command": "python3 /path/to/context-feeder/engine/counter.py reset"
        }]
      }
    ]
  }
}
```

### 5. 끝

다음 메시지에 "에러 처리" 또는 "try catch"가 포함되면, Context Feeder가 API 에러 처리 규칙을 Claude 컨텍스트에 자동 주입합니다. Claude가 보고, 따르고, 매번.

---

## 폴더 구조

```
context-feeder/
├── engine/                  # 핵심 엔진 (이것만 복사하면 동작)
│   ├── prompt_handler.sh    # 3단 체인 오케스트레이터
│   ├── tag_search.py        # 키워드 매칭 파서
│   ├── counter.py           # 태그 랭킹 시스템
│   ├── tag_injector.sh      # 랭킹 기반 컨텍스트 인젝터
│   └── scanner.py           # toml 순회 → tags.json 자동 갱신
│
├── config/                  # 사용자 설정
│   ├── tags.json            # 키워드 → 파일 매핑 DB
│   ├── scan_roots.toml      # 스캐너 루트 경로
│   └── settings.json        # Claude Code hooks 템플릿
│
├── contexts/                # 컨텍스트 파일 (여기에 규칙 작성)
│   ├── coding-standards.toml
│   └── architecture-guide.toml
│
└── examples/                # 추가 주입 패턴 예시
    ├── boot-injector.sh     # 세션 시작 시 컨텍스트 로딩
    ├── heart-injector.sh    # 주기적 재주입 (시간 기준)
    └── pre-injector.sh      # 도구별 규칙 주입 (Edit/Write 직전)
```

---

## 고급 기능

### 자동 스캐너

tags.json을 수동으로 편집하는 대신 스캐너가 자동 생성:

```bash
# config/scan_roots.toml에 컨텍스트 디렉토리 경로 설정 후:
python engine/scanner.py
```

### 쿨타임

같은 파일은 30분 이내 재주입되지 않습니다 (설정 가능). 같은 키워드가 반복 등장할 때 컨텍스트 범람을 방지합니다.

### 세션 리셋

세션 시작마다 카운터가 세션 카운트를 리셋합니다. 매 세션 깨끗하게 시작합니다.

---

## 요구 사항

- **Claude Code** (hooks 지원 버전)
- **Python 3.11+** (`tomllib` 내장) 또는 `pip install tomli`
- **Bash** (Windows에서는 Git Bash 사용)

---

## 비교

| 도구 | 방식 | Context Feeder |
|------|------|----------------|
| CLAUDE.md | 시작 시 1회 읽기, 모델이 관련성 판단 | **매칭되는 메시지마다 강제 주입** |
| RAG + 벡터DB | 임베딩 + 유사도 검색 + 인프라 필요 | **JSON 키워드 매칭 + 쉘 스크립트, 인프라 제로** |
| Claude-Mem | 세션 메모리 (과거 관찰) | **규칙/지식 주입 (현재 컨텍스트)** |
| Skills | 모델이 호출 여부 선택 | **시스템이 강제 전달, 모델 선택 없음** |

---

## 라이선스

MIT — [LICENSE](LICENSE) 참조

---

Made by **Leo KIM** · AI Automation Engineer · [@leokim_KR](https://x.com/leokim_KR)
---

## 📺 영상

[![영상 보기](https://img.youtube.com/vi/9Z3eW1VVQ8c/maxresdefault.jpg)](https://youtu.be/9Z3eW1VVQ8c)
