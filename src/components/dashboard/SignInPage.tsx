/*
 * Sign In Page Component
 * Allows existing users to log in
 */

import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

interface FormData {
  username: string;
  password: string;
}

interface FormErrors {
  username?: string;
  password?: string;
}

const SignInPage = () => {
  const [formData, setFormData] = useState<FormData>({
    username: '',
    password: ''
  });
  const [errors, setErrors] = useState<FormErrors>({});
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState('');
  const navigate = useNavigate();

  // Check if user is already logged in
  useEffect(() => {
    const token = localStorage.getItem('token');
    if (token) {
      navigate('/dashboard');
    }
  }, [navigate]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
    // Clear error when user starts typing
    if (errors[name as keyof FormErrors]) {
      setErrors(prev => ({
        ...prev,
        [name]: ''
      }));
    }
  };

  const validateForm = () => {
    const newErrors: FormErrors = {};

    if (!formData.username.trim()) {
      newErrors.username = 'Username is required';
    }

    if (!formData.password) {
      newErrors.password = 'Password is required';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!validateForm()) {
      return;
    }

    setLoading(true);
    setMessage('');

    // Check if it's a demo login
    if (formData.username === 'admin' && formData.password === 'admin123') {
      // Simulate demo login
      localStorage.setItem('token', 'demo_token');  // Use a demo token
      localStorage.setItem('user', JSON.stringify({
        id: 1,
        username: 'admin',
        email: 'admin@geminsights.com',
        firstName: 'Demo',
        lastName: 'Admin'
      }));

      setMessage('Demo login successful! Redirecting...');
      setTimeout(() => {
        navigate('/dashboard');
      }, 1000);
      setLoading(false);
      return;
    }

    try {
      // Call backend API for sign in
      const response = await fetch('/api/signin', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          username: formData.username,
          password: formData.password
        })
      });

      const result = await response.json();

      if (result.success) {
        // Store token in localStorage
        localStorage.setItem('token', result.user_id.toString());
        
        // Fetch user profile to get complete user details
        try {
          const profileResponse = await fetch('/api/profile', {
            headers: {
              'Authorization': `Bearer ${result.user_id}`
            }
          });
          
          if (profileResponse.ok) {
            const profileData = await profileResponse.json();
            if (profileData.success && profileData.user) {
              localStorage.setItem('user', JSON.stringify(profileData.user));
            } else {
              // Fallback: create basic user object if profile fetch fails
              localStorage.setItem('user', JSON.stringify({
                id: result.user_id,
                username: formData.username,
                email: '',  // Will be populated when profile loads
                firstName: '',
                lastName: ''
              }));
            }
          } else {
            // Fallback: create basic user object if profile fetch fails
            localStorage.setItem('user', JSON.stringify({
              id: result.user_id,
              username: formData.username,
              email: '',
              firstName: '',
              lastName: ''
            }));
          }
        } catch (profileError) {
          console.error('Error fetching profile:', profileError);
          // Fallback: create basic user object
          localStorage.setItem('user', JSON.stringify({
            id: result.user_id,
            username: formData.username,
            email: '',
            firstName: '',
            lastName: ''
          }));
        }

        setMessage('Login successful! Redirecting...');
        setTimeout(() => {
          navigate('/dashboard');
        }, 1000);
      } else {
        setMessage(result.message || 'Login failed');
      }
    } catch (error) {
      console.error('Signin error:', error);
      setMessage('Network error. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleDemoLogin = () => {
    setFormData({
      username: 'admin',
      password: 'admin123'
    });
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-background to-muted flex items-center justify-center p-4">
      <div className="bg-card rounded-2xl shadow-xl p-8 w-full max-w-md">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-foreground mb-2">Welcome Back</h1>
          <p className="text-muted-foreground">Sign in to your GeM Insights account</p>
        </div>

        {message && (
          <div className={`mb-6 p-4 rounded-lg ${
            message.includes('successful') ? 'bg-success/10 text-success' : 'bg-destructive/10 text-destructive'
          }`}>
            {message}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          <div>
            <label htmlFor="username" className="block text-sm font-medium text-foreground mb-2">
              Username
            </label>
            <input
              type="text"
              id="username"
              name="username"
              value={formData.username}
              onChange={handleChange}
              className={`w-full px-4 py-3 border rounded-lg focus:ring-2 focus:outline-none transition-colors ${
                errors.username 
                  ? 'border-destructive focus:ring-destructive/20'
                  : 'border-border focus:ring-primary/20 focus:border-primary'
              }`}
              placeholder="Enter your username"
            />
            {errors.username && (
              <p className="mt-1 text-sm text-destructive">{errors.username}</p>
            )}
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium text-foreground mb-2">
              Password
            </label>
            <input
              type="password"
              id="password"
              name="password"
              value={formData.password}
              onChange={handleChange}
              className={`w-full px-4 py-3 border rounded-lg focus:ring-2 focus:outline-none transition-colors ${
                errors.password 
                  ? 'border-destructive focus:ring-destructive/20'
                  : 'border-border focus:ring-primary/20 focus:border-primary'
              }`}
              placeholder="Enter your password"
            />
            {errors.password && (
              <p className="mt-1 text-sm text-destructive">{errors.password}</p>
            )}
          </div>

          <div className="flex items-center justify-between">
            <div className="flex items-center">
              <input
                id="remember-me"
                name="remember-me"
                type="checkbox"
                className="h-4 w-4 text-primary focus:ring-primary border-border rounded"
              />
              <label htmlFor="remember-me" className="ml-2 block text-sm text-foreground">
                Remember me
              </label>
            </div>
            <div className="text-sm">
              <button
                type="button"
                className="font-medium text-primary hover:text-primary/80 transition-colors"
              >
                Forgot password?
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-primary hover:bg-primary/90 text-primary-foreground font-semibold py-3 px-4 rounded-lg transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {loading ? 'Signing In...' : 'Sign In'}
          </button>
        </form>

        <div className="mt-6 p-4 bg-primary/5 rounded-lg border border-primary/10">
          <div className="text-sm text-primary font-medium mb-2">Demo Credentials:</div>
          <div className="text-sm text-primary/80 mb-2">Username: <span className="font-mono bg-primary/10 px-2 py-1 rounded">admin</span></div>
          <div className="text-sm text-primary/80 mb-3">Password: <span className="font-mono bg-primary/10 px-2 py-1 rounded">admin123</span></div>
          <button
            onClick={handleDemoLogin}
            className="w-full bg-primary hover:bg-primary/90 text-primary-foreground font-semibold py-2 px-4 rounded-lg transition-colors"
          >
            Use Demo Login
          </button>
        </div>

        <div className="mt-6 text-center">
          <p className="text-muted-foreground">
            Don't have an account?{' '}
            <button
              onClick={() => navigate('/signup')}
              className="text-primary hover:text-primary/80 font-medium transition-colors"
            >
              Sign Up
            </button>
          </p>
        </div>
      </div>
    </div>
  );
};

export default SignInPage;