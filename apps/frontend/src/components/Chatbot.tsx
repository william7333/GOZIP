'use client'

import React, { useState, useEffect, useLayoutEffect, useRef } from 'react'
import type { useChat } from '@/hooks/useChat'
import ReactMarkdown from 'react-markdown'

// 순위별 색상 정의
const rankColors: Record<number, { bg: string; border: string; badge: string }> = {
  1: { bg: 'bg-amber-50', border: 'border-l-4 border-amber-400', badge: 'bg-amber-400 text-white' },
  2: { bg: 'bg-slate-100', border: 'border-l-4 border-slate-400', badge: 'bg-slate-400 text-white' },
  3: { bg: 'bg-orange-50', border: 'border-l-4 border-orange-400', badge: 'bg-orange-400 text-white' },
};

const defaultRankColor = { bg: 'bg-gray-50', border: 'border-l-4 border-gray-300', badge: 'bg-gray-400 text-white' };

// AI 응답에서 추가질문 섹션을 분리하는 함수
const extractSuggestedQuestions = (content: string): { mainContent: string; questions: string[] } => {
  // 추가질문 패턴: 다양한 형식 지원 (이모지 유무, 띄어쓰기 다양)
  const suggestionPattern = /(?:👍|✨|💡)?\s*추가\s*질문[^\n]*(?:제안)?[^\n]*/i;
  const match = content.match(suggestionPattern);

  if (!match) {
    return { mainContent: content, questions: [] };
  }

  const splitIndex = content.indexOf(match[0]);
  const mainContent = content.substring(0, splitIndex).trim();
  const questionSection = content.substring(splitIndex + match[0].length).trim();

  // 줄바꿈으로 질문들 분리, 순번 제거
  const questions = questionSection
    .split(/\n/)
    .map(q => q.trim().replace(/^\d+\.\s*/, '')) // 앞의 "1.", "2." 등 순번 제거
    .filter(q => q.length > 0 && !q.match(/^👍/));

  return { mainContent, questions };
};

// AI 응답에서 입력 예시를 분리하는 함수
const extractInputExamples = (content: string): { mainContent: string; examples: string[] } => {
  // 입력 예시 패턴: **입력 예시**, 입력 예시, 선택 가능한 유형 등
  const headerRegex = /(?:\*\*|\#\#)?\s*(?:입력\s*예시|선택\s*가능한\s*유형)(?:\*\*|\#\#)?/i;
  const match = content.match(headerRegex);

  if (!match) return { mainContent: content, examples: [] };

  const splitIndex = match.index!;
  const mainContent = content.substring(0, splitIndex).trim();
  const examplesSection = content.substring(splitIndex + match[0].length).trim();

  const examples = examplesSection
    .split(/\n/)
    .map(line => line.trim())
    .filter(line => line.match(/^[•\-\*]\s/)) // 불릿으로 시작하는 줄만 필터링
    .map(line => {
      let text = line.replace(/^[•\-\*]\s*/, '').trim(); // 불릿 제거
      // 따옴표 제거 (양쪽 모두 있을 때만)
      if (text.startsWith('"') && text.endsWith('"')) {
        text = text.slice(1, -1);
      }
      return text;
    });

  return { mainContent, examples };
};

// AI 응답을 순위별로 파싱하는 함수
const parseRankedContent = (content: string): { rank: number | null; content: string }[] => {
  // 순위 패턴: 1순위, 2순위, **1순위**, 1위, **1위** 등
  const rankPattern = /(?:#{1,3}\s*)?(?:\*\*)?(?:🥇|🥈|🥉)?(\d+)(?:순위|위)(?:\*\*)?[:\s]*/g;

  const parts: { rank: number | null; content: string }[] = [];
  const matches: { index: number; rank: number; fullMatch: string }[] = [];

  let match;
  while ((match = rankPattern.exec(content)) !== null) {
    matches.push({
      index: match.index,
      rank: parseInt(match[1]),
      fullMatch: match[0]
    });
  }

  if (matches.length === 0) {
    return [{ rank: null, content }];
  }

  // 첫 번째 순위 전의 텍스트 (인트로)
  if (matches[0].index > 0) {
    const introContent = content.substring(0, matches[0].index).trim();
    if (introContent) {
      parts.push({ rank: null, content: introContent });
    }
  }

  // 각 순위별 콘텐츠 분리
  for (let i = 0; i < matches.length; i++) {
    const currentMatch = matches[i];
    const nextMatch = matches[i + 1];
    const startIndex = currentMatch.index + currentMatch.fullMatch.length;
    const endIndex = nextMatch ? nextMatch.index : content.length;
    const rankContent = content.substring(startIndex, endIndex).trim();
    if (rankContent) {
      parts.push({ rank: currentMatch.rank, content: rankContent });
    }
  }

  return parts;
};

export default function Chatbot({ chat }: { chat: ReturnType<typeof useChat> }) {
  const { sessions, active, isLoading, send } = chat
  const currentSessionId = active?.id
  const messages = active?.messages ?? []
  const [inputValue, setInputValue] = useState('')
  const [showHistoryModal, setShowHistoryModal] = useState(false)
  const viewport = useRef<HTMLDivElement>(null)
  const lastMessage = useRef<HTMLDivElement>(null)
  const latest = messages[messages.length - 1]

  useLayoutEffect(() => {
    const pane = viewport.current
    const last = lastMessage.current
    if (!pane || !last) return
    // Keep the page fixed. Show the start of long replies and the bottom of short ones.
    const top = last.getBoundingClientRect().top - pane.getBoundingClientRect().top + pane.scrollTop
    pane.scrollTop = isLoading ? pane.scrollHeight : Math.max(0, top - 16)
  }, [currentSessionId, latest?.id, isLoading])

  useEffect(() => { setInputValue('') }, [currentSessionId])

  // 모달 열릴 때 배경 스크롤 막기
  useEffect(() => {
    if (showHistoryModal) {
      document.body.style.overflow = 'hidden'
    } else {
      document.body.style.overflow = 'unset'
    }

    return () => {
      document.body.style.overflow = 'unset'
    }
  }, [showHistoryModal])

  const formatTime = (date: Date) => {
    const hours = date.getHours().toString().padStart(2, '0')
    const minutes = date.getMinutes().toString().padStart(2, '0')
    return `${hours}:${minutes}`
  }

  const formatDate = (date: Date) => {
    const now = new Date()
    const diff = now.getTime() - date.getTime()
    const diffDays = Math.floor(diff / (1000 * 60 * 60 * 24))

    if (diffDays === 0) return '오늘'
    if (diffDays === 1) return '어제'
    if (diffDays < 7) return `${diffDays}일 전`

    return date.toLocaleDateString('ko-KR', { month: 'short', day: 'numeric' })
  }

  const handleSendMessage = () => {
    if (!inputValue.trim() || isLoading) return
    void send(inputValue)
    setInputValue('')
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.nativeEvent.isComposing && !e.shiftKey) {
      e.preventDefault()
      handleSendMessage()
    }
  }

  const handleSelectSession = (id: string) => {
    chat.select(id)
    setShowHistoryModal(false)
  }

  const handleDeleteSession = (id: string, e: React.MouseEvent) => {
    e.stopPropagation()
    if (confirm('이 대화를 삭제하시겠습니까?')) chat.remove(id)
  }

  return (
    <>
      <div className="flex flex-col h-full bg-white rounded-xl border"
        style={{ height: 'calc(100vh - 120px)' }}
      >

        {/* 헤더 */}
        <div className="flex justify-between p-4 border-b">
          <h2 className="text-lg font-bold text-black">매물 추천 챗봇</h2>

          <div className="flex items-center gap-2">
            {/* 새 채팅(+ 버튼) */}
            <button
              aria-label="새 대화" onClick={() => chat.select(null)}
              className="w-9 h-9 flex items-center justify-center rounded-full border border-[var(--color-border)] text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-hover)] transition-colors"
            >
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
              >
                <path d="M12 5v14M5 12h14" strokeLinecap="round" />
              </svg>
            </button>

            {/* 과거 대화보기 버튼 */}
            <button
              onClick={() => setShowHistoryModal(true)}
              className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-[var(--color-text-secondary)] border border-[var(--color-border)] rounded-lg hover:bg-[var(--color-bg-hover)] transition-colors"
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 20 20"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
              >
                <path
                  d="M10 18C14.4183 18 18 14.4183 18 10C18 5.58172 14.4183 2 10 2C5.58172 2 2 5.58172 2 10C2 14.4183 5.58172 18 10 18Z"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <path
                  d="M10 6V10L13 13"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              채팅 내역
            </button>
          </div>
        </div>

        {/* 메시지 영역 */}
        {chat.storageError && <p role="alert">이 브라우저에 대화 기록을 저장할 수 없어요.</p>}
        <div ref={viewport} aria-label="대화 내용" className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-6 space-y-4 [overflow-anchor:none]">
          {messages.length === 0 && !isLoading ? (
            /* 초기 화면 - 환영 메시지 및 추천 질문 */
            <div className="flex flex-col items-center justify-center h-full space-y-6">
              {/* 환영 메시지 */}
              <div className="text-center">
                <h3 className="text-2xl font-bold text-[var(--color-primary)] mb-2">안녕하세요!</h3>
                <p className="text-sm text-[var(--color-text-secondary)]">AI 매물 상담사가 도와드릴게요</p>
              </div>

              {/* 추천 질문 버튼 */}
              <div className="flex flex-wrap gap-3 justify-center max-w-md">
                <button
                  disabled={isLoading} onClick={() => send('강남 원룸 추천해줘')}
                  className="px-4 py-2 bg-white border-2 border-purple-200 text-purple-600 rounded-full text-sm font-medium hover:bg-purple-50 hover:border-purple-300 transition-all shadow-sm"
                >
                  강남 원룸 추천해줘
                </button>
                <button
                  disabled={isLoading} onClick={() => send('전세 매물 알려줘')}
                  className="px-4 py-2 bg-white border-2 border-purple-200 text-purple-600 rounded-full text-sm font-medium hover:bg-purple-50 hover:border-purple-300 transition-all shadow-sm"
                >
                  전세 매물 알려줘
                </button>
                <button
                  disabled={isLoading} onClick={() => send('교통 좋은 곳 어디야?')}
                  className="px-4 py-2 bg-white border-2 border-purple-200 text-purple-600 rounded-full text-sm font-medium hover:bg-purple-50 hover:border-purple-300 transition-all shadow-sm"
                >
                  교통 좋은 곳 어디야?
                </button>
              </div>
            </div>
          ) : (
            /* 기존 메시지 표시 */
            <>
              {messages.map(message => (
                <div key={message.id} ref={message === latest ? lastMessage : undefined}>
                  {message.type === 'user' ? (
                    /* 사용자 메시지 */
                    <div className="flex justify-end">
                      <div className="max-w-[75%] p-4 rounded-lg bg-sky-100 text-gray-900">
                        <p className="text-sm whitespace-pre-wrap break-words">
                          {message.content}
                        </p>
                        <p className="text-xs mt-2 text-gray-500">
                          {formatTime(message.timestamp)}
                        </p>
                      </div>
                    </div>
                  ) : (
                    /* AI 메시지 - 순위별 개별 말풍선 */
                    (() => {
                      // 1. 추가 질문 분리
                      const { mainContent: contentWithoutQs, questions } = extractSuggestedQuestions(message.content);
                      // 2. 입력 예시 분리
                      const { mainContent: finalContent, examples } = extractInputExamples(contentWithoutQs);

                      return (
                        <div className="space-y-3">
                          {parseRankedContent(finalContent).map((part, partIndex, arr) => {
                            const colors = part.rank
                              ? (rankColors[part.rank] || defaultRankColor)
                              : { bg: 'bg-gray-100', border: '', badge: '' };

                            return (
                              <div key={`${message.id}-${partIndex}`} className="flex justify-start">
                                <div className={`w-[85%] p-4 rounded-lg ${colors.bg} ${colors.border}`}>
                                  {part.rank && (
                                    <div className="flex items-center gap-2 mb-2">
                                      <span className={`px-2 py-0.5 rounded-full text-xs font-bold ${colors.badge}`} style={{ color: '#ffffff' }}>
                                        {part.rank === 1 && '🥇 '}
                                        {part.rank === 2 && '🥈 '}
                                        {part.rank === 3 && '🥉 '}
                                        {part.rank}위
                                      </span>
                                    </div>
                                  )}
                                  <div className="prose prose-sm max-w-none text-gray-900">
                                    <ReactMarkdown
                                      components={{
                                        p: ({ children }) => (
                                          <p className="mb-2 last:mb-0 leading-relaxed whitespace-pre-wrap text-[15px]">
                                            {children}
                                          </p>
                                        ),
                                        ul: ({ children }) => (
                                          <ul className="mb-3 space-y-1 list-none pl-1">
                                            {children}
                                          </ul>
                                        ),
                                        li: ({ children }) => (
                                          <li className="mb-1">{children}</li>
                                        ),
                                        a: ({ href, children }) => {
                                          const text = String(children);
                                          if (text.includes('상세보기')) {
                                            return (
                                              <div className="flex justify-end mt-3 not-prose">
                                                <a
                                                  href={href}
                                                  className="font-bold text-black-600 hover:text-black-800 hover:underline"
                                                >
                                                  {children}
                                                </a>
                                              </div>
                                            );
                                          }
                                          return (
                                            <a href={href} className="text-black-600 hover:underline">
                                              {children}
                                            </a>
                                          );
                                        },
                                      }}
                                    >
                                      {part.content}
                                    </ReactMarkdown>
                                  </div>
                                  {partIndex === arr.length - 1 && questions.length === 0 && (
                                    <p className="text-xs mt-2 text-gray-500">
                                      {formatTime(message.timestamp)}
                                    </p>
                                  )}
                                </div>
                              </div>
                            );
                          })}

                          {/* 입력 예시 섹션 - 칩 형태 (본문 바로 뒤) */}
                          {examples.length > 0 && (
                            <div className="flex justify-start">
                              <div className="w-[85%]">
                                <p className="text-xs font-bold text-gray-500 mb-2 ml-1">👇 이렇게 질문해보세요</p>
                                <div className="flex flex-wrap gap-2">
                                  {examples.map((example, exIndex) => (
                                    <button
                                      key={exIndex}
                                      disabled={isLoading} onClick={() => send(example)}
                                      className="px-3 py-1.5 bg-white border border-indigo-200 text-indigo-600 text-sm rounded-full hover:bg-indigo-50 transition-all shadow-sm"
                                    >
                                      {example}
                                    </button>
                                  ))}
                                </div>
                              </div>
                            </div>
                          )}

                          {/* 추가질문 섹션 - 별도 말풍선, 2열 그리드 */}
                          {questions.length > 0 && (
                            <div className="flex justify-start">
                              <div className="w-[85%] p-4 rounded-lg bg-purple-50 border-l-4 border-purple-400">
                                <div className="flex items-center gap-2 mb-3">
                                  <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-purple-400 text-white" style={{ color: '#ffffff' }}>
                                    💡 추가질문
                                  </span>
                                </div>
                                <div className="grid grid-cols-2 gap-2">
                                  {questions.map((question, qIndex) => (
                                    <button
                                      key={qIndex}
                                      disabled={isLoading} onClick={() => send(question)}
                                      className="text-left px-3 py-2 bg-white border border-purple-200 rounded-lg text-sm text-purple-700 hover:bg-purple-100 hover:border-purple-300 transition-colors"
                                    >
                                      {question}
                                    </button>
                                  ))}
                                </div>
                                <p className="text-xs mt-3 text-gray-500">
                                  {formatTime(message.timestamp)}
                                </p>
                              </div>
                            </div>
                          )}
                        </div>
                      );
                    })()
                  )}
                </div>
              ))}

              {isLoading && (
                <div role="status" className="inline-flex items-center gap-2 rounded-xl bg-slate-100 px-4 py-3 text-sm text-slate-600">
                  <span aria-hidden="true" className="h-2 w-2 rounded-full bg-blue-500 motion-safe:animate-pulse" />
                  답변을 준비하고 있어요…
                </div>
              )}
            </>
          )}
        </div>

        {/* 입력 영역 */}
        <div className="p-4 border-t flex gap-2">
          <input
            value={inputValue}
            onChange={e => setInputValue(e.target.value)}
            onKeyDown={handleKeyDown}
            className="flex-1 border rounded px-3 py-2 text-sm"
            placeholder="궁금한 매물 정보를 물어보세요"
            disabled={isLoading}
          />
          <button
            onClick={handleSendMessage}
            disabled={isLoading || !inputValue.trim()}
            className="px-4 py-2 bg-blue-600 text-white rounded disabled:opacity-50 text-sm"
          >
            전송
          </button>
        </div>
      </div>

      {/* 과거 대화 모달 */}
      {showHistoryModal && (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center">
          <div
            className="absolute inset-0 bg-black/70 backdrop-blur-md"
            onClick={() => setShowHistoryModal(false)}
          />
          <div className="relative bg-white rounded-xl shadow-[var(--shadow-xl)] w-full max-w-2xl max-h-[70vh] flex flex-col z-[10000]">
            <div className="flex items-center justify-between p-6 border-b">
              <h3 className="text-xl font-semibold text-[var(--color-primary)]">
                과거 대화 내역
              </h3>
              <button
                onClick={() => setShowHistoryModal(false)}
                className="p-2 hover:bg-[var(--color-bg-hover)] rounded-lg transition-colors"
              >
                <svg
                  width="20"
                  height="20"
                  viewBox="0 0 24 24"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path
                    d="M18 6L6 18M6 6L18 18"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                  />
                </svg>
              </button>
            </div>
            <div className="p-6 overflow-y-auto flex-1">
              {sessions.length === 0 ? (
                <p className="text-sm text-[var(--color-text-tertiary)] text-center py-8">
                  저장된 대화가 없습니다
                </p>
              ) : (
                <div className="space-y-3">
                  {sessions.map(session => (
                    <div
                      key={session.id}
                      onClick={() => handleSelectSession(session.id)}
                      className={`p-4 rounded-lg cursor-pointer transition-colors border ${currentSessionId === session.id
                        ? 'bg-blue-50 border-[var(--color-primary)]'
                        : 'bg-white hover:bg-[var(--color-bg-hover)] border-[var(--color-border-light)]'
                        }`}
                    >
                      <div className="flex justify-between items-start gap-3">
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-medium text-[var(--color-text-primary)] truncate">
                            {session.title}
                          </p>
                          <p className="text-xs text-[var(--color-text-tertiary)] mt-1">
                            {formatDate(session.updatedAt)}
                          </p>
                        </div>
                        <button
                          onClick={e => handleDeleteSession(session.id, e)}
                          className="flex-shrink-0 text-[var(--color-text-tertiary)] hover:text-red-600 transition-colors p-1"
                        >
                          <svg
                            className="w-4 h-4"
                            fill="none"
                            stroke="currentColor"
                            viewBox="0 0 24 24"
                          >
                            <path
                              strokeLinecap="round"
                              strokeLinejoin="round"
                              strokeWidth={2}
                              d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"
                            />
                          </svg>
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )
      }
    </>
  )
}
