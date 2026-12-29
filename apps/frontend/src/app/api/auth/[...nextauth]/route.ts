import NextAuth from "next-auth";
import CredentialsProvider from "next-auth/providers/credentials";
import axios from "axios";

const handler = NextAuth({
    providers: [
        CredentialsProvider({
            name: "Credentials",
            credentials: {
                email: { label: "이메일", type: "email", placeholder: "example@email.com" },
                password: { label: "비밀번호", type: "password" },
            },
            async authorize(credentials) {
                if (!credentials?.email || !credentials.password) {
                    throw new Error("이메일과 비밀번호를 입력해주세요.");
                }

                try {
                    const serverApiUrl = process.env.SERVER_API_URL || process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
                    const response = await axios.post(
                        `${serverApiUrl}/api/users/auth/login/`,
                        {
                            email: credentials.email,
                            password: credentials.password,
                        }
                    );

                    const data = response.data;

                    return {
                        id: String(data.user.id),
                        email: data.user.email,
                        name: data.user.username,
                        image: data.user.profile_image_data || data.user.profile_image,
                        accessToken: data.tokens.access,
                        refreshToken: data.tokens.refresh,
                        isNewUser: data.isNewUser,
                        surveyCompleted: data.surveyCompleted,
                        userId: data.user.id,
                    };
                } catch (error) {
                    if (axios.isAxiosError(error) && error.response?.status === 400) return null;
                    throw new Error("로그인 서버에 연결할 수 없습니다.");
                }
            },
        }),
    ],
    callbacks: {
        async jwt({ token, user, trigger, session }) {
            // Initial sign in - user 객체의 정보를 token에 저장
            if (user) {
                token.accessToken = user.accessToken;
                token.refreshToken = user.refreshToken;
                token.isNewUser = user.isNewUser;
                token.surveyCompleted = user.surveyCompleted;
                token.userId = user.userId;
                token.picture = user.image ?? token.picture;
            }
            if (trigger === "update" && session?.user?.surveyCompleted === true) {
                token.isNewUser = false;
                token.surveyCompleted = true;
            }
            return token;
        },
        async session({ session, token }) {
            // Session에 token 정보 전달
            if (session.user) {
                session.user.id = token.sub!;
                session.user.accessToken = token.accessToken as string;
                session.user.refreshToken = token.refreshToken as string;
                session.user.isNewUser = token.isNewUser as boolean;
                session.user.surveyCompleted = token.surveyCompleted as boolean;
                session.user.userId = token.userId as number;
                if (token.picture) {
                    session.user.image = token.picture as string;
                }
            }
            return session;
        },
        async redirect({ url, baseUrl }) {
            // 로그인 후 리다이렉트 처리
            // url에 callbackUrl 파라미터가 있으면 그곳으로, 없으면 /main으로
            if (url.startsWith("/")) return `${baseUrl}${url}`;
            else if (new URL(url).origin === baseUrl) return url;
            return `${baseUrl}/main`;
        },
    },
    pages: {
        signIn: '/login',
    },
});

export { handler as GET, handler as POST };
