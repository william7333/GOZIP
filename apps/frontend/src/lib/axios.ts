import axios from 'axios';
import { getSession, signOut } from 'next-auth/react';

const axiosInstance = axios.create({
    baseURL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
    timeout: 10000,
});

// NextAuth renews both Django tokens in the server-side JWT callback.
export async function currentSession() {
    const session = await getSession();
    if (session?.authError === 'expired') {
        await signOut({ callbackUrl: '/login' });
        throw new Error('다시 로그인해 주세요.');
    }
    if (session?.authError || (session && !session.user.accessToken)) {
        throw new Error('로그인 서버에 연결할 수 없습니다.');
    }
    return session;
}

axiosInstance.interceptors.request.use(async config => {
    const session = await currentSession();
    if (session?.user.accessToken) {
        config.headers.Authorization = `Bearer ${session.user.accessToken}`;
    }
    return config;
});

export default axiosInstance;
