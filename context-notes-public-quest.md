# 컨텍스트 노트 — 공개 퀘스트 통합 공략

- 공개 화면은 `_refined_on`이 항상 False(정제 링크 노출 방지, context-notes-refined-world.md). 퀘스트 공략은 refined.quest·quest_route가 없으면 404라,
  공개 퀘스트 공략·검색 엔드포인트만 예외로 정제를 읽게 했다(`PUBLIC_REFINED_ENDPOINTS`). 다른 공개 화면은 그대로 원본.
- 단일 공략 화면은 퀘스트 상세 팝업에서만 열려 공개 범위에서 뺐다.
