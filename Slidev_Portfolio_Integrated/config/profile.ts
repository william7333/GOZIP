// 연락처를 비우면 해당 항목을 표시하지 않습니다.
export default {
  name: '이태호',
  email: 'jinthth1437@naver.com',
  phone: '010-9198-3585',
  github: '',
  role: 'AI Engineer',
  skills: [
    '키워드·벡터 검색을 결합한 RAG 시스템 설계',
    'LangGraph 기반 멀티턴 챗봇 개발',
    '평가 데이터셋 구축과 검색·답변 품질 개선',
  ],
  project: 'GOZIP',
  education: [
    ['2019.03 – 2025.08', '서경대학교 전자공학과 졸업'],
    ['2025.02 – 2025.07', '서경 SW아카데미 수료', 'AI·빅데이터 기반 웹 서비스 개발과 기업 연계 프로젝트'],
    ['2025.07 – 2026.01', 'SK네트웍스 Family AI 캠프 수료', '문서 임베딩과 벡터 검색을 활용한 RAG 챗봇 개발'],
    // https://sesac.seoul.kr/sesac/course/offline/courseDetail.do?crsSn=1218
    ['2026.12 – 현재', 'OCI 기반 AI 데이터센터 엔지니어 양성과정 수강 중', '클라우드 인프라 구축, DB 운영·복구 및 Kubernetes 실습', 'SeSAC 도봉캠퍼스'],
  ],
  awards: {
    date: '2025-07-01',
    summary: '동일 프로젝트 2관왕',
    prizes: [
      { title: '대상', category: '프로젝트 경진대회', source: '서경SW아카데미' },
      { title: '금상', category: 'AI 부문', source: '서경대학교 AI기술 융합연구 교육센터' },
    ],
  },
  projects: [
    {
      name: '정신상담 챗봇',
      label: 'MindCare',
      url: 'https://github.com/william7333/MentalCounseling_RAG',
      example: '요즘 잠을 잘 못 자고 무기력해요.',
      focus: '정보 질문과 상담 요청을 구분',
      description: '질환을 묻는 질문에는 국가정신건강정보포털 자료를 검색합니다. 고민을 털어놓으면 감정과 상황을 파악하는 대화로 전환합니다.',
      detail: '대화에서 감정, 수면 변화 등 7개 항목을 기록하고 아직 확인하지 않은 내용을 이어서 묻습니다.',
    },
    {
      name: '국민·우리은행 대출·예적금 추천 챗봇',
      label: 'BankQA',
      url: 'https://github.com/william7333/BankQA_RAG',
      example: '두 은행의 전세자금대출 조건을 비교해 줘.',
      focus: '상품 조건과 약관을 함께 검색',
      description: '질문에서 은행과 상품 유형을 파악해 SQL로 후보를 좁힙니다. 이어서 약관과 상품 설명서에서 질문과 관련된 문단을 벡터 검색으로 찾습니다.',
      detail: '검색한 문단이 질문과 얼마나 관련 있는지 평가하고, 근거가 부족하면 검색어를 바꿔 다시 찾습니다.',
    },
  ],
}
