'use client'

import './globals.css'
import Header from '@/components/Header'
import Footer from '@/components/Footer'
import AuthProvider from '@/components/AuthProvider'

export default function RootLayout({
    children,
}: {
    children: React.ReactNode
}) {

    return (
        <html lang="ko">
            <body>
                <AuthProvider>
                    <div className="min-h-screen bg-[#F0F8FF]">
                        <div className="relative z-10">
                            <Header />
                            {children}
                            <Footer />
                        </div>
                    </div>
                </AuthProvider>
            </body>
        </html>
    )
}
