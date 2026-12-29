'use client'

import { FormEvent, useEffect, useState } from 'react'
import { signIn, useSession } from 'next-auth/react'
import { useRouter } from 'next/navigation'
import axios from 'axios'

export default function LoginPage() {
    const router = useRouter()
    const { data: session, status } = useSession()
    const [register, setRegister] = useState(false)
    const [pending, setPending] = useState(false)
    const [error, setError] = useState('')

    useEffect(() => {
        if (session?.user) {
            const survey = session.user.isNewUser && !session.user.surveyCompleted
            router.replace(survey ? '/preferenceSurvey' : '/main')
        }
    }, [session, router])

    async function submit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        const email = String(form.get('email')).trim()
        const password = String(form.get('password'))
        if (register && password !== form.get('confirm')) {
            setError('비밀번호가 일치하지 않습니다.')
            return
        }
        setError('')
        setPending(true)
        try {
            if (register) {
                await axios.post(`${process.env.NEXT_PUBLIC_API_URL}/api/users/auth/register/`, { email, password })
                setRegister(false)
            }
            const result = await signIn('credentials', { redirect: false, email, password })
            if (!result?.ok || result.error) {
                setError(register ? '가입이 완료되었습니다. 다시 로그인해 주세요.'
                    : result?.error === 'CredentialsSignin' ? '이메일 또는 비밀번호를 확인해 주세요.'
                    : '로그인 서버에 연결할 수 없습니다.')
            }
        } catch (err) {
            const data = axios.isAxiosError(err) && err.response?.data
            setError(data?.email?.[0] || data?.password?.[0] || data?.non_field_errors?.[0] ||
                data?.detail || '요청을 처리하지 못했습니다. 다시 시도해 주세요.')
        } finally {
            setPending(false)
        }
    }

    const input = 'mt-2 w-full rounded-xl border border-slate-300 px-4 py-3 focus:outline-blue-600'
    const title = register ? '회원가입' : '로그인'
    return (
        <main className="flex min-h-screen items-center justify-center px-5 py-24">
            <section className="w-full max-w-md rounded-3xl bg-white p-8 text-slate-900 shadow-lg">
                <p className="font-bold tracking-widest text-blue-600">GOZIP</p>
                <h1 className="mb-7 mt-2 text-3xl font-bold">{title}</h1>
                <form onSubmit={submit} className="space-y-5">
                    <label className="block">이메일
                        <input className={input} name="email" type="email" autoComplete="email" required />
                    </label>
                    <label className="block">비밀번호
                        <input className={input} name="password" type="password" required
                            minLength={register ? 8 : undefined} placeholder={register ? '8자 이상' : undefined}
                            autoComplete={register ? 'new-password' : 'current-password'} />
                    </label>
                    {register && <label className="block">비밀번호 확인
                        <input className={input} name="confirm" type="password" autoComplete="new-password" required />
                    </label>}
                    {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
                    <button disabled={pending || status !== 'unauthenticated'}
                        className="w-full rounded-xl bg-blue-600 py-3 font-semibold text-white hover:bg-blue-700 disabled:opacity-60">
                        {pending ? '처리 중…' : title}
                    </button>
                </form>
                <button disabled={pending} onClick={() => { setRegister(!register); setError('') }}
                    className="mt-6 w-full text-sm text-blue-700 hover:underline">
                    {register ? '이미 계정이 있으신가요? 로그인' : '처음이신가요? 회원가입'}
                </button>
            </section>
        </main>
    )
}
