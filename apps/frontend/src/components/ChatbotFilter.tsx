// apps/frontend/src/components/ChatbotFilter.tsx
'use client';

import type { FilterInfo } from '@/api/chatApi';

interface ChatbotFilterProps {
    filterInfo: FilterInfo | null;
    onReset: () => void;
    onToggle?: () => void;
}

const facilities: Record<string, string> = {
    subway: '지하철역', park: '공원', convenience: '편의점', safety: '안전시설',
    hospital: '병원', general_hospital: '종합병원', pharmacy: '약국', university: '대학교',
};

export default function ChatbotFilter({ filterInfo, onToggle, onReset }: ChatbotFilterProps) {
    const details = filterInfo?.details;
    const price = details?.deal_type === '매매' ? '매매가' : details?.deal_type === '전세' ? '전세가' : '보증금';
    const prices = [
        details?.min_deposit != null && `${price} ${details.min_deposit.toLocaleString('ko-KR')}만원 이상`,
        details?.max_deposit && `${price} ${details.max_deposit}`,
        details?.min_rent != null && `월세 ${details.min_rent.toLocaleString('ko-KR')}만원 이상`,
        details?.max_rent && `월세 ${details.max_rent}`,
    ].filter(Boolean).join(' / ');
    const constraints = Object.entries(details?.limits ?? {}).flatMap(([key, limit]) => {
        const label = facilities[key] ?? key;
        return [
            limit.dist != null && `${label} 직선 ${limit.dist}m 이내`,
            limit.time != null && `${label} 도보 ${limit.time}분 이내`,
        ].filter(Boolean);
    });
    if (details?.max_size != null) constraints.unshift(`전용면적 ${details.max_size}평 이하`);

    return (
        <div className="bg-white border border-[var(--color-border-light)] rounded-xl p-6 shadow-[var(--shadow-md)]">
            {/* 헤더 - LandListFilter와 동일한 스타일 */}
            <div className="flex items-center justify-between mb-6">
                <h3 className="text-lg font-semibold text-[var(--color-primary)]">
                    🤖 AI 챗봇 필터
                </h3>
                <div className="flex items-center gap-2">
                    {/* 일반 필터로 전환 버튼 */}
                    <button
                        onClick={onToggle}
                        className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-[var(--color-primary)] border border-[var(--color-primary)] rounded-lg hover:bg-[var(--color-primary-light)] transition-colors"
                    >
                        <svg width="14" height="14" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">
                            <path d="M2 2h12M4 6h8M6 10h4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
                        </svg>
                        일반 필터
                    </button>

                    {/* 초기화 버튼 */}
                    <button
                        onClick={onReset}
                        className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-red-600 border border-red-300 rounded-lg hover:bg-red-50 hover:border-red-400 transition-colors"
                    >
                        <svg width="14" height="14" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">
                            <path d="M14 8C14 11.3137 11.3137 14 8 14C4.68629 14 2 11.3137 2 8C2 4.68629 4.68629 2 8 2C11.3137 2 14 4.68629 14 8Z" stroke="currentColor" strokeWidth="1.5" />
                            <path d="M10 6L6 10M6 6L10 10" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
                        </svg>
                        초기화
                    </button>
                </div>
            </div>

            {/* 필터 정보 표시 */}
            {filterInfo && filterInfo.details ? (
                <div className="space-y-4">
                    {/* 검색 조건 요약 */}
                    <div className="p-4 bg-purple-50 border border-purple-200 rounded-lg">
                        <p className="text-sm text-purple-700">{filterInfo.summary}</p>
                    </div>

                    {/* 필터 상세 - LandListFilter와 비슷한 그리드 레이아웃 */}
                    <div className="flex items-end gap-4 flex-wrap">
                        {/* 위치 */}
                        {filterInfo.details.location && (
                            <div className="flex-1 min-w-[120px] space-y-2">
                                <label className="block text-sm font-medium text-[var(--color-text-secondary)]">
                                    📍 위치
                                </label>
                                <div className="px-4 py-2.5 border border-[var(--color-border)] rounded-lg text-sm text-[var(--color-text-primary)] bg-gray-50">
                                    {filterInfo.details.location}
                                </div>
                            </div>
                        )}

                        {/* 거래 유형 */}
                        {filterInfo.details.deal_type && (
                            <div className="flex-1 min-w-[100px] space-y-2">
                                <label className="block text-sm font-medium text-[var(--color-text-secondary)]">
                                    🏠 거래유형
                                </label>
                                <div className="px-4 py-2.5 border border-[var(--color-border)] rounded-lg text-sm text-[var(--color-text-primary)] bg-gray-50">
                                    {filterInfo.details.deal_type}
                                </div>
                            </div>
                        )}

                        {/* 건물 유형 */}
                        {filterInfo.details.building_type && (
                            <div className="flex-1 min-w-[100px] space-y-2">
                                <label className="block text-sm font-medium text-[var(--color-text-secondary)]">
                                    🏢 건물용도
                                </label>
                                <div className="px-4 py-2.5 border border-[var(--color-border)] rounded-lg text-sm text-[var(--color-text-primary)] bg-gray-50">
                                    {filterInfo.details.building_type}
                                </div>
                            </div>
                        )}

                        {/* 가격 조건 */}
                        {prices && (
                            <div className="flex-1 min-w-[140px] space-y-2">
                                <label className="block text-sm font-medium text-[var(--color-text-secondary)]">
                                    💰 가격조건
                                </label>
                                <div className="px-4 py-2.5 border border-[var(--color-border)] rounded-lg text-sm text-[var(--color-text-primary)] bg-gray-50">
                                    {prices}
                                </div>
                            </div>
                        )}
                    </div>

                    {/* 추가 조건들 - 태그 형태 */}
                    <div className="flex flex-wrap gap-2 pt-2">
                        {constraints.map(label => (
                            <span key={String(label)} className="px-3 py-1.5 text-xs bg-sky-50 text-sky-800 border border-sky-200 rounded-full">
                                {label}
                            </span>
                        ))}
                        {/* 방향 */}
                        {filterInfo.details.direction && (
                            <span className="px-3 py-1.5 text-xs bg-yellow-50 text-yellow-700 border border-yellow-200 rounded-full">
                                ☀️ {filterInfo.details.direction}
                            </span>
                        )}

                        {/* 시설 */}
                        {filterInfo.details.facilities?.map((facility, idx) => (
                            <span key={`fac-${idx}`} className="px-3 py-1.5 text-xs bg-cyan-50 text-cyan-700 border border-cyan-200 rounded-full">
                                🎯 {facility}
                            </span>
                        ))}

                        {/* 옵션 */}
                        {filterInfo.details.options?.map((option, idx) => (
                            <span key={`opt-${idx}`} className="px-3 py-1.5 text-xs bg-indigo-50 text-indigo-700 border border-indigo-200 rounded-full">
                                🔧 {option}
                            </span>
                        ))}

                        {/* 제외 조건 */}
                        {filterInfo.details.excluded_floors?.map((floor, idx) => (
                            <span key={`ex-${idx}`} className="px-3 py-1.5 text-xs bg-red-50 text-red-700 border border-red-200 rounded-full">
                                🚫 {floor} 제외
                            </span>
                        ))}

                        {/* 스타일 */}
                        {filterInfo.details.style?.map((s, idx) => (
                            <span key={`sty-${idx}`} className="px-3 py-1.5 text-xs bg-purple-50 text-purple-700 border border-purple-200 rounded-full">
                                ✨ {s}
                            </span>
                        ))}
                    </div>
                </div>
            ) : (
                <div className="p-8 text-center text-gray-500">
                    <p>챗봇과 대화하여 필터 정보를 생성하세요.</p>
                </div>
            )}
        </div>
    );
}
