import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { AppProvider } from './context/AppContext';
import { Layout } from './components/Layout';
import { LandingPage } from './pages/LandingPage';
import { AuthPage } from './pages/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { BuildingManagementPage } from './pages/BuildingManagementPage';
import { LiveEvacuationMapPage } from './pages/LiveEvacuationMapPage';
import { DisasterSimulationPage } from './pages/DisasterSimulationPage';
import { EvacuationManagementPage } from './pages/EvacuationManagementPage';
import { AnalyticsReportsPage } from './pages/AnalyticsReportsPage';
import { AIAssistantPage } from './pages/AIAssistantPage';
import { SettingsPage } from './pages/SettingsPage';

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/auth" element={<AuthPage />} />
      <Route
        path="/dashboard"
        element={
          <Layout>
            <DashboardPage />
          </Layout>
        }
      />
      <Route
        path="/buildings"
        element={
          <Layout>
            <BuildingManagementPage />
          </Layout>
        }
      />
      <Route
        path="/map"
        element={
          <Layout>
            <LiveEvacuationMapPage />
          </Layout>
        }
      />
      <Route
        path="/simulation"
        element={
          <Layout>
            <DisasterSimulationPage />
          </Layout>
        }
      />
      <Route
        path="/evacuation"
        element={
          <Layout>
            <EvacuationManagementPage />
          </Layout>
        }
      />
      <Route
        path="/analytics"
        element={
          <Layout>
            <AnalyticsReportsPage />
          </Layout>
        }
      />
      <Route
        path="/assistant"
        element={
          <Layout>
            <AIAssistantPage />
          </Layout>
        }
      />
      <Route
        path="/settings"
        element={
          <Layout>
            <SettingsPage />
          </Layout>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppProvider>
          <AppRoutes />
        </AppProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
