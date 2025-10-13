import Link from 'next/link'
import { ArrowRightIcon, ChartBarIcon, CpuChipIcon, ShieldCheckIcon } from '@heroicons/react/24/outline'

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-brand-50 to-primary-50">
      {/* Navigation */}
      <nav className="flex items-center justify-between px-6 py-4 lg:px-8">
        <div className="flex items-center">
          <div className="flex items-center space-x-2">
            <CpuChipIcon className="h-8 w-8 text-brand-600" />
            <span className="text-xl font-bold text-gray-900">AmplyAI</span>
          </div>
        </div>
        <div className="flex items-center space-x-4">
          <Link href="/login" className="text-gray-600 hover:text-gray-900">
            Sign In
          </Link>
          <Link href="/register" className="btn-primary">
            Get Started
          </Link>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="px-6 py-24 lg:px-8">
        <div className="mx-auto max-w-4xl text-center">
          <h1 className="text-4xl font-bold tracking-tight text-gray-900 sm:text-6xl">
            Autonomous Marketing{' '}
            <span className="text-gradient">AI Agent</span>
          </h1>
          <p className="mt-6 text-lg leading-8 text-gray-600 sm:text-xl">
            Automate and optimize your paid and organic marketing efforts with AI-powered
            multi-agent orchestration. Built specifically for small and mid-size businesses.
          </p>
          <div className="mt-10 flex items-center justify-center gap-x-6">
            <Link href="/register" className="btn-primary px-8 py-3 text-base">
              Start Free Trial
              <ArrowRightIcon className="ml-2 h-4 w-4" />
            </Link>
            <Link href="#features" className="btn-outline px-8 py-3 text-base">
              Learn More
            </Link>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" className="py-24 bg-white">
        <div className="mx-auto max-w-7xl px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <h2 className="text-3xl font-bold tracking-tight text-gray-900 sm:text-4xl">
              Everything you need to scale your marketing
            </h2>
            <p className="mt-4 text-lg text-gray-600">
              Our AI agents handle the complexity so you can focus on growing your business.
            </p>
          </div>

          <div className="mx-auto mt-16 max-w-2xl sm:mt-20 lg:mt-24 lg:max-w-none">
            <dl className="grid max-w-xl grid-cols-1 gap-x-8 gap-y-16 lg:max-w-none lg:grid-cols-3">
              <div className="flex flex-col">
                <dt className="flex items-center gap-x-3 text-base font-semibold leading-7 text-gray-900">
                  <CpuChipIcon className="h-5 w-5 flex-none text-brand-600" />
                  Multi-Agent Orchestration
                </dt>
                <dd className="mt-4 flex flex-auto flex-col text-base leading-7 text-gray-600">
                  <p className="flex-auto">
                    Specialized AI agents for content generation, audience targeting, analytics,
                    and brand compliance work together seamlessly.
                  </p>
                </dd>
              </div>

              <div className="flex flex-col">
                <dt className="flex items-center gap-x-3 text-base font-semibold leading-7 text-gray-900">
                  <ChartBarIcon className="h-5 w-5 flex-none text-brand-600" />
                  Cross-Platform Analytics
                </dt>
                <dd className="mt-4 flex flex-auto flex-col text-base leading-7 text-gray-600">
                  <p className="flex-auto">
                    Real-time RoAS tracking across Instagram, Facebook, TikTok, and LinkedIn
                    with actionable optimization recommendations.
                  </p>
                </dd>
              </div>

              <div className="flex flex-col">
                <dt className="flex items-center gap-x-3 text-base font-semibold leading-7 text-gray-900">
                  <ShieldCheckIcon className="h-5 w-5 flex-none text-brand-600" />
                  Brand Compliance Audit
                </dt>
                <dd className="mt-4 flex flex-auto flex-col text-base leading-7 text-gray-600">
                  <p className="flex-auto">
                    Computer vision-powered brand compliance checks ensure all generated
                    content aligns with your brand guidelines.
                  </p>
                </dd>
              </div>
            </dl>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="bg-brand-600 py-16">
        <div className="mx-auto max-w-7xl px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <h2 className="text-3xl font-bold tracking-tight text-white">
              Ready to amplify your marketing?
            </h2>
            <p className="mt-4 text-lg text-brand-100">
              Join SMBs already using AmplyAI to scale their marketing efforts with AI.
            </p>
            <div className="mt-8">
              <Link href="/register" className="btn bg-white text-brand-600 hover:bg-gray-100 px-8 py-3 text-base font-medium">
                Start Your Free Trial
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-gray-900 py-12">
        <div className="mx-auto max-w-7xl px-6 lg:px-8">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <CpuChipIcon className="h-6 w-6 text-brand-400" />
              <span className="text-lg font-semibold text-white">AmplyAI</span>
            </div>
            <p className="text-sm text-gray-400">
              © 2024 AmplyAI. All rights reserved.
            </p>
          </div>
        </div>
      </footer>
    </div>
  )
}