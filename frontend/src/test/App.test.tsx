import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { LandingPage } from '../pages/LandingPage';
import { AuthPage } from '../pages/AuthPage';
import { AuthProvider } from '../context/AuthContext';

describe('AI-Powered Emergency Evacuation System Frontend Components', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders Landing Page with core evacuation value proposition and CTA buttons', () => {
    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>
    );
    expect(screen.getByText(/Safest Evacuation Route/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Start Disaster Simulation/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Open Live Evacuation Map/i })).toBeInTheDocument();
  });

  it('switches between Sign In and Register tabs and populates demo credentials', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <AuthPage />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getByRole('button', { name: /Sign In to Command Center/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Register/i }));
    expect(screen.getByPlaceholderText(/Dr\. Sarah Chen/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Admin Account/i));
    expect(screen.getByDisplayValue('admin@evacuation.ai')).toBeInTheDocument();
  });
});
