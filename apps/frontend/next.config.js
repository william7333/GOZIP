const path = require('path');
require('dotenv').config({ path: path.resolve(__dirname, '../../.env') });

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
  },
  images: {
    unoptimized: true,
    remotePatterns: [
      {
        protocol: 'https',
        hostname: 'img.peterpanz.com',
        pathname: '/**',
      },
      {
        protocol: 'https',
        hostname: 'cdn.peterpanz.com',
        pathname: '/**',
      },
      {
        protocol: 'https',
        hostname: 'ic.zigbang.com',
        pathname: '/**',
      },
    ],
    // Zigbang hotlink protection 우회
    dangerouslyAllowSVG: true,
    contentDispositionType: 'attachment',
    contentSecurityPolicy: "default-src 'self'; script-src 'none'; sandbox;",
  },
  async rewrites() {
    return [
      {
        source: '/rag/:path*',
        destination: `${process.env.SERVER_RAG_URL || 'http://localhost:8001'}/:path*`,
      },
      {
        source: '/api/:path((?!auth/).*)',
        destination: `${process.env.SERVER_API_URL || 'http://localhost:8000'}/api/:path`,
      },
    ];
  },
}

module.exports = nextConfig
