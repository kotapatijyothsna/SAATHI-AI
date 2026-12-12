import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import { AccessibilityProvider } from "./context/AccessibilityContext";
import { AuthProvider } from "./context/AuthContext";
import DashboardLayout from "./layouts/DashboardLayout";
import ChatPage from "./pages/ChatPage";
import DashboardPage from "./pages/DashboardPage";
import HouseholdPage from "./pages/HouseholdPage";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import MedicationsPage from "./pages/MedicationsPage";
import NotificationsPage from "./pages/NotificationsPage";
import RegisterPage from "./pages/RegisterPage";
import RemindersPage from "./pages/RemindersPage";
import RoutinesPage from "./pages/RoutinesPage";
import SafetyPage from "./pages/SafetyPage";
import SettingsPage from "./pages/SettingsPage";
import SocialPage from "./pages/SocialPage";
import TasksPage from "./pages/TasksPage";
import JourneysPage from "./pages/JourneysPage";
import JourneyDetailPage from "./pages/JourneyDetailPage";
import FamilyCirclePage from "./pages/FamilyCirclePage";
import TrustedContactsPage from "./pages/TrustedContactsPage";
import VoiceAssistantPage from "./pages/VoiceAssistantPage";

export default function App() {
  return (
    <AuthProvider>
      <AccessibilityProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route
              element={
                <ProtectedRoute>
                  <DashboardLayout />
                </ProtectedRoute>
              }
            >
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/chat" element={<ChatPage />} />
              <Route path="/voice" element={<VoiceAssistantPage />} />
              <Route path="/medications" element={<MedicationsPage />} />
              <Route path="/routines" element={<RoutinesPage />} />
              <Route path="/reminders" element={<RemindersPage />} />
              <Route path="/safety" element={<SafetyPage />} />
              <Route path="/contacts" element={<TrustedContactsPage />} />
              <Route path="/household" element={<HouseholdPage />} />
              <Route path="/social" element={<SocialPage />} />
              <Route path="/journeys" element={<JourneysPage />} />
              <Route path="/journeys/:journeyId" element={<JourneyDetailPage />} />
              <Route path="/tasks" element={<TasksPage />} />
              <Route path="/family" element={<FamilyCirclePage />} />
              <Route path="/notifications" element={<NotificationsPage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AccessibilityProvider>
    </AuthProvider>
  );
}
