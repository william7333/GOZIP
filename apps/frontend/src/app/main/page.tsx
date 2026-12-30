/**
 * MainPage - PropTech Chatbot Interface
 * 
 * 메인 페이지 - 2컬럼 레이아웃
 * 
 * - 좌측: 필터 패널 + 매물 리스트
 * - 우측: 챗봇 영역 (sticky 고정)
 * 
 * ★ 핵심: 
 * - 일반 필터: LandListFilter + 일반 LandList (사용자 직접 필터링)
 * - 챗봇 필터: ChatbotFilter + 챗봇 LandList (AI 추천 매물)
 * - 두 리스트는 완전히 분리되어 독립적으로 동작
 */

'use client';

import { useState, useCallback, useEffect } from 'react';
import dynamic from 'next/dynamic';
import LandListFilter from '@/components/LandListFilter';
import ChatbotFilter from '@/components/ChatbotFilter';
import LandList from '@/components/LandList';
import ChatbotList from '@/components/ChatbotList';
import useBackendUserGuard from '@/hooks/useBackendUserGuard';
import { LandFilterParams, Land } from '@/types/land';
import { fetchLandsByNumbers } from '@/api/landApi';
import { useSession } from 'next-auth/react';
import { useChat } from '@/hooks/useChat';

// Chatbot을 동적 import (SSR 비활성화)
const Chatbot = dynamic(() => import('@/components/Chatbot'), {
    ssr: false,
});

// sessionStorage에서 필터 값 로드
const loadFilterFromStorage = (): LandFilterParams => {
    if (typeof window === 'undefined') return {};
    try {
        const saved = sessionStorage.getItem('landListFilter');
        if (!saved) return {};
        const parsed = JSON.parse(saved);
        return {
            district: parsed.district || parsed.selectedRegion || undefined,
            dong: parsed.dong || parsed.selectedDong || undefined,
            transaction_type: parsed.transaction_type || parsed.selectedTransaction || undefined,
            building_type: parsed.building_type || parsed.selectedBuilding || undefined,
        };
    } catch {
        return {};
    }
};

export default function MainPage() {
    useBackendUserGuard();
    const { data, status } = useSession();
    if (status === 'loading') return null;
    const owner = data?.user.id ?? 'guest';
    return <SearchPage key={owner} owner={owner} />;
}

function SearchPage({ owner }: { owner: string }) {
    const chat = useChat(owner);
    const { showChatbotFilter, toggle: handleToggleChatbotFilter } = chat;
    const chatbotFilterInfo = chat.active?.recommendation?.filter ?? null;
    const [filterParams, setFilterParams] = useState<LandFilterParams>({});
    const handleFilterChange = useCallback((params: LandFilterParams) => setFilterParams(params), []);

    useEffect(() => {
        setFilterParams(loadFilterFromStorage());
    }, []);

    return (
        <div className="max-w-[1440px] mx-auto px-8 py-8">
            {/* 2컬럼 그리드 레이아웃 - 반반 */}
            <div className="grid grid-cols-2 gap-8 isolate">
                {/* 좌측: 필터 + 매물 리스트 */}
                <main className="space-y-6 z-0">
                    {/* ★★★ 챗봇 필터 모드일 때 ★★★ */}
                    {showChatbotFilter ? (
                        <>
                            {/* 챗봇 필터 UI */}
                            <ChatbotFilter
                                filterInfo={chatbotFilterInfo}
                                onReset={() => chat.select(null)}
                                onToggle={handleToggleChatbotFilter}
                            />

                            {/* 챗봇 추천 매물 리스트 (ChatbotList 컴포넌트 사용) */}
                            <RecommendedLands
                                numbers={chat.active?.recommendation?.numbers}
                                waiting={chat.isLoading}
                                onToggle={handleToggleChatbotFilter}
                            />
                        </>
                    ) : (
                        <>
                            {/* ★★★ 일반 필터 모드일 때 ★★★ */}
                            {/* 일반 필터 UI */}
                            <LandListFilter
                                onFilterChange={handleFilterChange}
                                chatbotFilterInfo={chatbotFilterInfo}
                                onToggleChatbotFilter={handleToggleChatbotFilter}
                            />

                            {/* 일반 매물 리스트 (API 필터링) */}
                            <LandList
                                filterParams={filterParams}
                            />
                        </>
                    )}
                </main>

                {/* 우측: 챗봇 영역 (sticky 고정) */}
                <aside className="sticky top-24 h-fit max-h-[calc(100vh-7rem)] z-10">
                    <Chatbot chat={chat} />
                </aside>
            </div>
        </div>
    );
}


function RecommendedLands({ numbers, waiting, onToggle }: {
    numbers?: string[];
    waiting: boolean;
    onToggle: () => void;
}) {
    const [result, setResult] = useState<{ numbers: string[]; lands: Land[] | null }>();

    useEffect(() => {
        if (!numbers?.length) return;
        const controller = new AbortController();
        fetchLandsByNumbers(numbers, controller.signal)
            .then(lands => { if (!controller.signal.aborted) setResult({ numbers, lands }); })
            .catch(() => { if (!controller.signal.aborted) setResult({ numbers, lands: null }); });
        return () => controller.abort();
    }, [numbers]);

    // Render only results belonging to the current response, including during a session switch.
    const lands = result?.numbers === numbers ? result?.lands : undefined;
    if (lands === null) return <p role="alert">추천 목록을 불러오지 못했어요. 대화 내역에서 다시 열어 주세요.</p>;
    return <ChatbotList chatbotProperties={lands ?? []} isLoading={waiting || (!!numbers?.length && !lands)} onToggle={onToggle} />;
}
