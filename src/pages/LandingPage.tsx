/*
 * Landing Page Component
 * Attractive landing page to encourage user signup
 */

import React from 'react';
import { ArrowRight, Search, TrendingUp, Shield, Zap, Menu, User } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

const LandingPage = () => {
  const navigate = useNavigate();

  const handleGetStarted = () => {
    navigate('/signup');
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-indigo-50 to-purple-50">
      {/* Header */}
      <header className="bg-white border-b sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          
          {/* Logo */}
          <div className="flex items-center gap-3">
            <div className="bg-primary text-primary-foreground p-2 rounded-lg">G</div>
            <span className="font-bold text-xl">GeM Insights</span>
          </div>

          {/* Nav Links */}
          <nav className="hidden md:flex gap-8 text-muted-foreground font-medium">
            <a href="#features" className="hover:text-primary">Features</a>
            <a href="#keywords" className="hover:text-primary">Keywords</a>
            <a href="#pricing" className="hover:text-primary">Pricing</a>
            <a href="#about" className="hover:text-primary">About</a>
          </nav>

          {/* Auth */}
          <div className="flex gap-3">
            <button 
              onClick={() => navigate('/signin')}
              className="px-4 py-2 text-primary"
            >
              Sign In
            </button>
            <button 
              onClick={handleGetStarted}
              className="px-4 py-2 bg-primary text-primary-foreground rounded-lg"
            >
              Sign Up
            </button>
          </div>
        </div>
      </header>
      
      {/* Hero Section */}
      <div className="max-w-7xl mx-auto px-6 pt-12 pb-20">
        <div className="flex flex-col lg:flex-row items-center justify-between gap-12">
          <div className="lg:w-1/2">
            <h1 className="text-4xl md:text-5xl lg:text-6xl font-bold text-foreground mb-6">
              Win More <span className="text-primary">GeM Tenders</span><br />
              with Smart Bid Intelligence
            </h1>
            <p className="text-xl text-muted-foreground mb-8">
              Track relevant GeM bids, score opportunities, and never miss a profitable tender.
              Powered by intelligent keyword matching & real-time alerts.
            </p>
            <div className="flex flex-col sm:flex-row gap-6">
              <div className="relative">
                <div className="absolute -top-6 right-0 animate-pulse">
                  <div className="bg-success text-success-foreground text-xs px-2 py-1 rounded-full whitespace-nowrap">NEW</div>
                </div>
                <button
                  onClick={handleGetStarted}
                  className="bg-primary hover:bg-primary/90 text-primary-foreground font-semibold py-4 px-8 rounded-xl transition-all duration-200 transform hover:scale-105 flex items-center justify-center group relative overflow-hidden"
                >
                  <span className="relative z-10">Get Started Free</span>
                  <ArrowRight className="ml-2 h-5 w-5 group-hover:translate-x-1 transition-transform relative z-10" />
                </button>
              </div>
              
              <div className="relative">
                <div className="absolute -top-6 right-0 animate-pulse">
                  <div className="bg-accent text-accent-foreground text-xs px-2 py-1 rounded-full whitespace-nowrap">PRO</div>
                </div>
                <button
                  onClick={() => navigate('/signin')}
                  className="border-2 border-border hover:border-primary text-foreground hover:text-primary font-semibold py-4 px-8 rounded-xl transition-all duration-200"
                >
                  <span>Sign In</span>
                </button>
              </div>
            </div>
            
            <div className="mt-10 flex flex-wrap gap-6 text-sm text-muted-foreground">
              <div className="flex items-center gap-2">
                ✅ Used by GeM sellers & service providers
              </div>
              <div className="flex items-center gap-2">
                🔒 Secure & compliant data handling
              </div>
              <div className="flex items-center gap-2">
                ⚡ Updated daily from GeM portal
              </div>
            </div>
            
            {/* Animated Bid Elements */}
            <div className="mt-12 grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-card p-4 rounded-lg shadow-md border-l-4 border-primary transition-transform hover:-translate-y-1 hover:shadow-lg">
                <div className="text-xs text-muted-foreground mb-1">Live GeM Bid</div>
                <div className="font-mono text-sm text-primary">GEM/2026/B/7129238</div>
                <div className="text-xs text-muted-foreground truncate">Supply of RFID equipment for library automation</div>
                <div className="flex justify-between items-center mt-2">
                  <span className="text-xs bg-success/10 text-success px-2 py-1 rounded">Score: 45</span>
                  <span className="text-xs bg-primary/10 text-primary px-2 py-1 rounded">New</span>
                </div>
              </div>
              
              <div className="bg-card p-4 rounded-lg shadow-md border-l-4 border-success transition-transform hover:-translate-y-1 hover:shadow-lg">
                <div className="text-xs text-muted-foreground mb-1">Live GeM Bid</div>
                <div className="font-mono text-sm text-success">GEM/2026/B/7110387</div>
                <div className="text-xs text-muted-foreground truncate">Camera surveillance system supply</div>
                <div className="flex justify-between items-center mt-2">
                  <span className="text-xs bg-success/10 text-success px-2 py-1 rounded">Score: 38</span>
                  <span className="text-xs bg-warning/10 text-warning px-2 py-1 rounded">Extended</span>
                </div>
              </div>
              
              <div className="bg-card p-4 rounded-lg shadow-md border-l-4 border-accent transition-transform hover:-translate-y-1 hover:shadow-lg">
                <div className="text-xs text-muted-foreground mb-1">Live GeM Bid</div>
                <div className="font-mono text-sm text-accent">GEM/2026/B/7078211</div>
                <div className="text-xs text-muted-foreground truncate">Software licensing for government offices</div>
                <div className="flex justify-between items-center mt-2">
                  <span className="text-xs bg-success/10 text-success px-2 py-1 rounded">Score: 52</span>
                  <span className="text-xs bg-destructive/10 text-destructive px-2 py-1 rounded">Closing Soon</span>
                </div>
              </div>
            </div>
          </div>
          
          <div className="lg:w-1/2 flex justify-center">
            <div className="bg-card rounded-2xl shadow-2xl p-8 max-w-md w-full">
              <div className="text-center mb-6">
                <div className="bg-primary/10 w-16 h-16 rounded-full flex items-center justify-center mx-auto mb-4">
                  <Search className="h-8 w-8 text-primary" />
                </div>
                <h2 className="text-2xl font-bold text-foreground">Smart Bid Discovery</h2>
                <p className="text-muted-foreground mt-2">Find relevant tenders in seconds</p>
              </div>
              
              <div className="space-y-4">
                <div className="flex items-center p-3 bg-success/5 rounded-lg">
                  <TrendingUp className="h-5 w-5 text-success mr-3" />
                  <div>
                    <p className="font-semibold text-foreground">Real-time Alerts</p>
                    <p className="text-sm text-muted-foreground">Instant notifications for new opportunities</p>
                  </div>
                </div>
                
                <div className="flex items-center p-3 bg-primary/5 rounded-lg">
                  <Shield className="h-5 w-5 text-primary mr-3" />
                  <div>
                    <p className="font-semibold text-foreground">Secure Platform</p>
                    <p className="text-sm text-muted-foreground">Enterprise-grade security</p>
                  </div>
                </div>
                
                <div className="flex items-center p-3 bg-accent/5 rounded-lg">
                  <Zap className="h-5 w-5 text-accent mr-3" />
                  <div>
                    <p className="font-semibold text-foreground">Lightning Fast</p>
                    <p className="text-sm text-muted-foreground">Scan thousands of bids instantly</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
      
      {/* What Are Keywords Section */}
      <section id="keywords" className="w-full bg-secondary py-20">
        <div className="max-w-6xl mx-auto px-6">
      
          <h2 className="text-4xl font-bold text-center text-foreground mb-4">
            What Are Keywords?
          </h2>
      
          <p className="text-xl text-muted-foreground text-center max-w-3xl mx-auto mb-12">
            Keywords help our system understand what kind of GeM bids matter to your business.
          </p>

          <div className="grid md:grid-cols-2 gap-10">

            {/* Keyword Matching */}
            <div className="bg-white p-8 rounded-xl shadow">
              <h3 className="text-2xl font-semibold mb-4 text-foreground">Keyword Matching</h3>
              <p className="text-muted-foreground mb-4">
                Keywords are specific terms or phrases found in GeM bid descriptions,
                such as <b>RFID</b>, <b>software</b>, <b>camera</b>, or <b>office supplies</b>.
              </p>

              <ul className="space-y-3 text-muted-foreground">
                <li>• System scans all new GeM bids for your keywords</li>
                <li>• Higher keyword matches = higher relevance score</li>
                <li>• You only see bids that matter to you</li>
              </ul>
            </div>

            {/* Scanning Process */}
            <div className="bg-white p-8 rounded-xl shadow">
              <h3 className="text-2xl font-semibold mb-4">Scanning Process</h3>
              <p className="text-muted-foreground mb-4">
                Our system automatically scans GeM bids against your keywords.
              </p>

              <ul className="space-y-3 text-muted-foreground">
                <li>• Free: Scans every 24 hours (delayed results)</li>
                <li>• Pro: Instant scan for new keywords</li>
                <li>• All plans: Daily automated scanning</li>
              </ul>
            </div>

          </div>
        </div>
      </section>

      {/* Our Plans */}
      <section id="pricing" className="w-full bg-white py-20">
        <div className="max-w-6xl mx-auto px-6">

          <h2 className="text-4xl font-bold text-center text-foreground mb-12">
            Our Plans
          </h2>

          <div className="grid md:grid-cols-2 gap-10">

            {/* Free */}
            <div className="border rounded-xl p-8">
              <h3 className="text-2xl font-bold mb-2 text-foreground">Free Plan</h3>
              <p className="text-muted-foreground mb-6">For trying out the platform</p>

              <ul className="space-y-3 mb-6">
                <li>✓ Basic bid scanning</li>
                <li>✓ 5 keywords</li>
                <li>✓ Relevance score up to 100</li>
                <li>✓ 24-hour delayed results</li>
              </ul>

              <button 
                onClick={handleGetStarted}
                className="w-full bg-foreground text-background py-3 rounded-lg"
              >
                Get Started Free
              </button>
            </div>

            {/* Pro */}
            <div className="border-2 border-primary rounded-xl p-8 shadow-xl scale-105">
              <h3 className="text-2xl font-bold mb-2 text-foreground">Premium Plan</h3>
              <p className="text-muted-foreground mb-6">For serious GeM sellers</p>

              <ul className="space-y-3 mb-6">
                <li>✓ Unlimited keywords</li>
                <li>✓ Advanced bid scanning</li>
                <li>✓ Custom keyword scans</li>
                <li>✓ Instant results for new keywords</li>
              </ul>

              <button 
                onClick={() => navigate('/signin')}
                className="w-full bg-primary text-primary-foreground py-3 rounded-lg"
              >
                Upgrade to Pro
              </button>
            </div>

          </div>
        </div>
      </section>

      {/* Everything You Need to Win GeM Bids */}
      <div className="py-16 bg-background">
        <div className="max-w-6xl mx-auto px-6">
          <div className="text-center mb-16">
            <h2 className="text-4xl font-bold text-foreground mb-4">
              Everything You Need to Win GeM Bids
            </h2>
            <p className="text-xl text-muted-foreground max-w-2xl mx-auto">
              Powerful tools to help you find, track, and win more government tenders
            </p>
          </div>

          <div className="grid md:grid-cols-3 gap-8">
            <div className="text-center p-6 rounded-xl bg-gradient-to-br from-primary/5 to-primary/10">
              <div className="bg-primary/10 w-12 h-12 rounded-full flex items-center justify-center mx-auto mb-4">
                <Search className="h-6 w-6 text-primary" />
              </div>
              <h3 className="text-xl font-semibold text-foreground mb-2">Smart keyword matching</h3>
              <p className="text-muted-foreground">Find relevant bids with intelligent keyword matching</p>
            </div>

            <div className="text-center p-6 rounded-xl bg-gradient-to-br from-success/5 to-success/10">
              <div className="bg-success/10 w-12 h-12 rounded-full flex items-center justify-center mx-auto mb-4">
                <TrendingUp className="h-6 w-6 text-success" />
              </div>
              <h3 className="text-xl font-semibold text-foreground mb-2">Relevance scoring</h3>
              <p className="text-muted-foreground">Focus on highest probability opportunities</p>
            </div>

            <div className="text-center p-6 rounded-xl bg-gradient-to-br from-accent/5 to-accent/10">
              <div className="bg-accent/10 w-12 h-12 rounded-full flex items-center justify-center mx-auto mb-4">
                <Zap className="h-6 w-6 text-accent" />
              </div>
              <h3 className="text-xl font-semibold text-foreground mb-2">Closing soon alerts</h3>
              <p className="text-muted-foreground">Never miss deadlines with instant notifications</p>
            </div>
          </div>
        </div>
      </div>
      
      {/* CTA Section */}
      <div className="py-16 bg-gradient-to-r from-primary to-primary/90">
        <div className="max-w-6xl mx-auto px-6 text-center">
          <h2 className="text-3xl md:text-4xl font-bold text-primary-foreground mb-4">
            Ready to Transform Your Bidding Strategy?
          </h2>
          <p className="text-xl text-primary-foreground/80 mb-8 max-w-2xl mx-auto">
            Join thousands of businesses winning more government contracts with GeM Insights
          </p>
          <button
            onClick={handleGetStarted}
            className="bg-primary-foreground text-primary hover:bg-primary-foreground/90 font-bold py-4 px-12 rounded-xl transition-all duration-200 transform hover:scale-105 text-lg"
          >
            Start Free Trial Now
          </button>
          <p className="text-primary-foreground/80 mt-3 text-sm">
            ⏳ Limited free accounts • Early users get lifetime benefits
          </p>
          <p className="text-primary-foreground/80 mt-4 text-sm">
            No credit card required • Cancel anytime • 14-day free trial
          </p>
        </div>
      </div>
    </div>
  );
};

export default LandingPage;