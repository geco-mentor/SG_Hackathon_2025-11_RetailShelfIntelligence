import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet, ActivityIndicator, Modal, TouchableOpacity, ScrollView, LogBox } from 'react-native';
import { NavigationContainer, useNavigation } from '@react-navigation/native';
import { createStackNavigator } from '@react-navigation/stack';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { LinearGradient } from 'expo-linear-gradient';
import { StoreProvider, useStore } from './src/context/StoreContext';
import CameraScreen from './src/screens/CameraScreen';
import HistoryScreen from './src/screens/HistoryScreen';
import SettingsScreen from './src/screens/SettingsScreen';
import LoginScreen from './src/screens/LoginScreen';
import DashboardScreen from './src/screens/DashboardScreen';
import MyActionsScreen from './src/screens/MyActionsScreen';
import PlaygroundScreen from './src/screens/PlaygroundScreen';
import { setLogoutCallback } from './src/services/api';
import Colors from './src/constants/colors';
import Spacing from './src/constants/spacing';
import Typography from './src/constants/typography';
import { Shadows } from './src/constants/theme';

// Disable error/warning overlays on the app screen
// Errors and warnings will still be logged to the console
LogBox.ignoreAllLogs(true);

const Stack = createStackNavigator();

// Helper function to convert role to display name
function getRoleDisplayName(role: string): string {
  const roleMap: { [key: string]: string } = {
    'store_staff': 'Store Staff',
    'store_manager': 'Store Manager',
    'regional_manager': 'Regional Manager',
    'brand_manager': 'Brand Manager',
  };
  return roleMap[role] || role;
}

function MenuModal({ visible, onClose }: any) {
  const navigation = useNavigation();
  const { user, selectedStore, logout } = useStore();

  const menuItems = [
    { name: 'Dashboard', screen: 'Dashboard' },
    { name: 'My Actions', screen: 'MyActions' },
    { name: 'Capture Shelf', screen: 'Camera' },
    { name: 'Media Playground', screen: 'Playground' },
    { name: 'Upload History', screen: 'History' },
    { name: 'Settings', screen: 'Settings' },
  ];

  const handleNavigate = (screen: string) => {
    navigation.navigate(screen as never);
    onClose();
  };

  const handleLogout = async () => {
    await logout();
    onClose();
  };

  return (
    <Modal
      visible={visible}
      animationType="slide"
      transparent={true}
      onRequestClose={onClose}
    >
      <TouchableOpacity
        style={styles.modalOverlay}
        activeOpacity={1}
        onPress={onClose}
      >
        <View style={styles.menuContainer} onStartShouldSetResponder={() => true}>
          {/* Header with User Info */}
          <LinearGradient
            colors={Colors.gradient.banner}
            style={styles.menuHeader}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 0 }}
          >
            <View style={styles.avatarContainer}>
              <LinearGradient
                colors={[Colors.primaryLight, Colors.primaryLighter]}
                style={styles.avatarGradient}
              >
                <Text style={styles.avatarText}>
                  {user?.name?.charAt(0).toUpperCase() || 'U'}
                </Text>
              </LinearGradient>
            </View>
            <Text style={styles.userName}>{user?.name || 'User'}</Text>
            {user?.role && <Text style={styles.userRole}>{getRoleDisplayName(user.role)}</Text>}
            <Text style={styles.userEmail}>{user?.email || ''}</Text>
            {selectedStore && (
              <View style={styles.storeInfo}>
                <Text style={styles.storeLabel}>Current Store:</Text>
                <Text style={styles.storeName}>{selectedStore.name}</Text>
              </View>
            )}
          </LinearGradient>

          {/* Divider */}
          <View style={styles.divider} />

          {/* Menu Items */}
          <ScrollView style={styles.menuItems}>
            {menuItems.map((item) => (
              <TouchableOpacity
                key={item.screen}
                style={styles.menuItem}
                onPress={() => handleNavigate(item.screen)}
              >
                <Text style={styles.menuItemText}>{item.name}</Text>
              </TouchableOpacity>
            ))}
          </ScrollView>

          {/* Divider */}
          <View style={styles.divider} />

          {/* Logout Button */}
          <TouchableOpacity style={styles.logoutButton} onPress={handleLogout}>
            <Text style={styles.logoutText}>Logout</Text>
          </TouchableOpacity>
        </View>
      </TouchableOpacity>
    </Modal>
  );
}

function Navigator({ menuVisible, setMenuVisible }: any) {
  const HamburgerButton = () => (
    <TouchableOpacity
      style={styles.hamburgerButton}
      onPress={() => setMenuVisible(true)}
    >
      <View style={styles.hamburgerLine} />
      <View style={styles.hamburgerLine} />
      <View style={styles.hamburgerLine} />
    </TouchableOpacity>
  );

  return (
    <>
      <Stack.Navigator
        screenOptions={{
          headerStyle: {
            backgroundColor: Colors.primary,
            elevation: 4,
            shadowOpacity: 0.3,
          },
          headerTintColor: Colors.textInverse,
          headerTitleStyle: {
            fontWeight: Typography.fontWeight.bold,
            fontSize: Typography.fontSize.xl,
          },
          headerLeft: () => <HamburgerButton />,
          headerBackground: () => (
            <LinearGradient
              colors={Colors.gradient.banner}
              style={{ flex: 1 }}
              start={{ x: 0, y: 0 }}
              end={{ x: 1, y: 0 }}
            />
          ),
        }}
      >
        <Stack.Screen
          name="Dashboard"
          component={DashboardScreen}
          options={{
            title: 'Dashboard',
            headerLeft: () => <HamburgerButton />,
          }}
        />
        <Stack.Screen
          name="MyActions"
          component={MyActionsScreen}
          options={{
            title: 'My Actions',
            headerLeft: () => <HamburgerButton />,
          }}
        />
        <Stack.Screen
          name="Camera"
          component={CameraScreen}
          options={{ title: 'Capture Shelf' }}
        />
        <Stack.Screen
          name="History"
          component={HistoryScreen}
          options={{ title: 'Upload History' }}
        />
        <Stack.Screen
          name="Settings"
          component={SettingsScreen}
          options={{ title: 'Settings' }}
        />
        <Stack.Screen
          name="Playground"
          component={PlaygroundScreen}
          options={{ title: 'Media Playground' }}
        />
      </Stack.Navigator>

      <MenuModal
        visible={menuVisible}
        onClose={() => setMenuVisible(false)}
      />
    </>
  );
}

function AppContent() {
  const { isAuthenticated, isLoading, logout } = useStore();
  const [showLogin, setShowLogin] = useState(true);
  const [menuVisible, setMenuVisible] = useState(false);

  // Register logout callback with API service
  useEffect(() => {
    setLogoutCallback(() => {
      console.log('[APP] Auto-logout triggered by API service');
      logout();
      setShowLogin(true);
    });
  }, [logout]);

  useEffect(() => {
    if (!isLoading) {
      setShowLogin(!isAuthenticated);
    }
  }, [isAuthenticated, isLoading]);

  if (isLoading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color={Colors.primary} />
        <Text style={styles.loadingText}>Loading...</Text>
      </View>
    );
  }

  if (showLogin) {
    return <LoginScreen onLoginSuccess={() => setShowLogin(false)} />;
  }

  return (
    <NavigationContainer>
      <Navigator menuVisible={menuVisible} setMenuVisible={setMenuVisible} />
    </NavigationContainer>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <StoreProvider>
        <AppContent />
      </StoreProvider>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#f9fafb',
  },
  loadingText: {
    marginTop: 16,
    fontSize: 16,
    color: '#6b7280',
    fontWeight: '500',
  },
  hamburgerButton: {
    padding: 16,
    marginLeft: 8,
  },
  hamburgerLine: {
    width: 24,
    height: 3,
    backgroundColor: '#fff',
    marginVertical: 2,
    borderRadius: 2,
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.5)',
    justifyContent: 'flex-start',
  },
  menuContainer: {
    width: '80%',
    maxWidth: 320,
    backgroundColor: '#fff',
    height: '100%',
    shadowColor: '#000',
    shadowOffset: { width: 2, height: 0 },
    shadowOpacity: 0.25,
    shadowRadius: 8,
    elevation: 5,
  },
  menuHeader: {
    padding: 24,
    paddingTop: 60,
  },
  avatarContainer: {
    width: 72,
    height: 72,
    borderRadius: 36,
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 16,
    borderWidth: 3,
    borderColor: '#fff',
  },
  avatarGradient: {
    width: '100%',
    height: '100%',
    borderRadius: 36,
    justifyContent: 'center',
    alignItems: 'center',
  },
  avatarText: {
    fontSize: 32,
    fontWeight: 'bold',
    color: '#fff',
  },
  userName: {
    fontSize: 20,
    fontWeight: 'bold',
    color: '#fff',
    marginBottom: 4,
  },
  userRole: {
    fontSize: 12,
    color: 'rgba(255, 255, 255, 0.9)',
    marginBottom: 4,
    fontWeight: '600',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  userEmail: {
    fontSize: 14,
    color: 'rgba(255, 255, 255, 0.85)',
    marginBottom: 12,
  },
  storeInfo: {
    backgroundColor: 'rgba(255, 255, 255, 0.2)',
    padding: 12,
    borderRadius: 8,
    marginTop: 8,
  },
  storeLabel: {
    fontSize: 12,
    color: '#bfdbfe',
    marginBottom: 4,
  },
  storeName: {
    fontSize: 14,
    fontWeight: '600',
    color: '#fff',
  },
  divider: {
    height: 1,
    backgroundColor: '#e5e7eb',
    marginVertical: 8,
  },
  menuItems: {
    flex: 1,
  },
  menuItem: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 16,
    marginHorizontal: 10,
    marginVertical: 4,
    borderRadius: 8,
  },
  menuItemText: {
    fontSize: 16,
    fontWeight: '500',
    color: '#6b7280',
  },
  logoutButton: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 16,
    marginHorizontal: 10,
    marginBottom: 16,
  },
  logoutText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#ef4444',
  },
});
