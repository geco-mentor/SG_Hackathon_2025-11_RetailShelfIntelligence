import React, { useState } from 'react';
import { View, Text, StyleSheet, TouchableOpacity, TextInput, ScrollView } from 'react-native';
import { StoreProvider, useStore } from './src/context/StoreContext';
import ApiService from './src/services/api';

function AppContent() {
  const [activeTab, setActiveTab] = useState('settings');
  const { storeId, setStoreId: setStoreIdContext } = useStore();
  const [tempStoreId, setTempStoreId] = useState(storeId || '');
  const [apiStatus, setApiStatus] = useState<'checking' | 'online' | 'offline'>('checking');

  const checkApiStatus = async () => {
    setApiStatus('checking');
    const isOnline = await ApiService.checkHealth();
    setApiStatus(isOnline ? 'online' : 'offline');
  };

  const handleSaveStoreId = async () => {
    if (!tempStoreId.trim()) {
      alert('Please enter a valid Store ID');
      return;
    }
    await setStoreIdContext(tempStoreId.trim().toUpperCase());
    alert('Store ID saved successfully');
  };

  React.useEffect(() => {
    checkApiStatus();
  }, []);

  return (
    <View style={styles.container}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.headerTitle}>Retail Shelf Intelligence</Text>
      </View>

      {/* Content */}
      <ScrollView style={styles.content}>
        {activeTab === 'settings' && (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Store Configuration</Text>

            <Text style={styles.label}>Store ID</Text>
            <TextInput
              style={styles.input}
              value={tempStoreId}
              onChangeText={setTempStoreId}
              placeholder="e.g., SG001, NY042"
              autoCapitalize="characters"
            />

            <TouchableOpacity style={styles.button} onPress={handleSaveStoreId}>
              <Text style={styles.buttonText}>Save Store ID</Text>
            </TouchableOpacity>

            {storeId && (
              <View style={styles.currentInfo}>
                <Text style={styles.currentLabel}>Current Store: </Text>
                <Text style={styles.currentValue}>{storeId}</Text>
              </View>
            )}

            <View style={styles.divider} />

            <Text style={styles.sectionTitle}>API Configuration</Text>

            <View style={styles.infoRow}>
              <Text style={styles.infoLabel}>API URL:</Text>
              <Text style={styles.infoValue}>http://localhost:8000</Text>
            </View>

            <View style={styles.infoRow}>
              <Text style={styles.infoLabel}>Status:</Text>
              <View
                style={[
                  styles.statusBadge,
                  apiStatus === 'online' && styles.statusOnline,
                  apiStatus === 'offline' && styles.statusOffline,
                ]}
              >
                <Text style={styles.statusText}>
                  {apiStatus === 'checking'
                    ? 'Checking...'
                    : apiStatus === 'online'
                    ? '🟢 Online'
                    : '🔴 Offline'}
                </Text>
              </View>
            </View>

            <TouchableOpacity style={styles.secondaryButton} onPress={checkApiStatus}>
              <Text style={styles.secondaryButtonText}>Test Connection</Text>
            </TouchableOpacity>

            <View style={styles.divider} />

            <Text style={styles.sectionTitle}>About</Text>
            <Text style={styles.aboutText}>Retail Shelf Intelligence</Text>
            <Text style={styles.aboutText}>Version 0.1.0</Text>
            <Text style={styles.aboutText}>
              Capture shelf images for AI-powered analysis and compliance checking.
            </Text>

            <View style={styles.divider} />

            <Text style={styles.sectionTitle}>Features Implemented</Text>
            <Text style={styles.helpText}>
              ✅ Camera with grid overlay{'\n'}
              ✅ Auto-tagging (store_id, aisle, timestamp){'\n'}
              ✅ Offline support with sync{'\n'}
              ✅ Upload to API with Scan ID{'\n'}
              ✅ History tracking{'\n'}
              ✅ Settings configuration{'\n\n'}
              Note: Camera requires iOS/Android device.{'\n'}
              Use Expo Go app or iOS Simulator to test camera.
            </Text>
          </View>
        )}

        {activeTab === 'camera' && (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Camera</Text>
            <View style={styles.noticeBox}>
              <Text style={styles.noticeText}>
                📷 Camera features are available on:
              </Text>
              <Text style={styles.noticeSubtext}>
                • iOS devices with Expo Go{'\n'}
                • iOS Simulator (npm run ios){'\n'}
                • Android devices with Expo Go
              </Text>
              <Text style={styles.noticeText} style={{ marginTop: 20 }}>
                The web version shows the UI but cannot access camera hardware.
              </Text>
            </View>
          </View>
        )}

        {activeTab === 'history' && (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Upload History</Text>
            <View style={styles.emptyContainer}>
              <Text style={styles.emptyText}>No upload history yet</Text>
              <Text style={styles.emptySubtext}>
                Capture shelf images to start tracking
              </Text>
            </View>
          </View>
        )}
      </ScrollView>

      {/* Bottom Navigation */}
      <View style={styles.tabBar}>
        <TouchableOpacity
          style={[styles.tab, activeTab === 'camera' && styles.tabActive]}
          onPress={() => setActiveTab('camera')}
        >
          <Text style={styles.tabIcon}>📷</Text>
          <Text style={[styles.tabLabel, activeTab === 'camera' && styles.tabLabelActive]}>
            Camera
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.tab, activeTab === 'history' && styles.tabActive]}
          onPress={() => setActiveTab('history')}
        >
          <Text style={styles.tabIcon}>📋</Text>
          <Text style={[styles.tabLabel, activeTab === 'history' && styles.tabLabelActive]}>
            History
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.tab, activeTab === 'settings' && styles.tabActive]}
          onPress={() => setActiveTab('settings')}
        >
          <Text style={styles.tabIcon}>⚙️</Text>
          <Text style={[styles.tabLabel, activeTab === 'settings' && styles.tabLabelActive]}>
            Settings
          </Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

export default function App() {
  return (
    <StoreProvider>
      <AppContent />
    </StoreProvider>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f5f5f5',
  },
  header: {
    backgroundColor: '#007AFF',
    padding: 20,
    paddingTop: 40,
  },
  headerTitle: {
    color: '#fff',
    fontSize: 20,
    fontWeight: 'bold',
  },
  content: {
    flex: 1,
  },
  section: {
    backgroundColor: '#fff',
    padding: 20,
    margin: 15,
    borderRadius: 10,
  },
  sectionTitle: {
    fontSize: 20,
    fontWeight: 'bold',
    marginBottom: 15,
    color: '#333',
  },
  label: {
    fontSize: 16,
    fontWeight: '600',
    marginBottom: 8,
    color: '#555',
  },
  input: {
    borderWidth: 1,
    borderColor: '#ddd',
    padding: 15,
    borderRadius: 10,
    fontSize: 16,
    marginBottom: 15,
  },
  button: {
    backgroundColor: '#007AFF',
    padding: 15,
    borderRadius: 10,
    alignItems: 'center',
  },
  buttonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: 'bold',
  },
  secondaryButton: {
    backgroundColor: '#f0f0f0',
    padding: 15,
    borderRadius: 10,
    alignItems: 'center',
    marginTop: 10,
  },
  secondaryButtonText: {
    color: '#007AFF',
    fontSize: 16,
    fontWeight: '600',
  },
  currentInfo: {
    flexDirection: 'row',
    marginTop: 15,
    padding: 15,
    backgroundColor: '#f0f0f0',
    borderRadius: 10,
  },
  currentLabel: {
    fontSize: 16,
    fontWeight: '600',
    color: '#555',
  },
  currentValue: {
    fontSize: 16,
    fontWeight: 'bold',
    color: '#007AFF',
  },
  divider: {
    height: 1,
    backgroundColor: '#e0e0e0',
    marginVertical: 20,
  },
  infoRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 15,
  },
  infoLabel: {
    fontSize: 16,
    fontWeight: '600',
    color: '#555',
  },
  infoValue: {
    fontSize: 14,
    color: '#777',
  },
  statusBadge: {
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 5,
  },
  statusOnline: {
    backgroundColor: '#E8F5E9',
  },
  statusOffline: {
    backgroundColor: '#FFEBEE',
  },
  statusText: {
    fontSize: 14,
    fontWeight: '600',
  },
  aboutText: {
    fontSize: 14,
    color: '#777',
    marginBottom: 5,
  },
  helpText: {
    fontSize: 14,
    color: '#555',
    lineHeight: 22,
  },
  noticeBox: {
    backgroundColor: '#FFF3CD',
    padding: 20,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#FFEAA7',
  },
  noticeText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#856404',
    marginBottom: 10,
  },
  noticeSubtext: {
    fontSize: 14,
    color: '#856404',
    lineHeight: 22,
  },
  emptyContainer: {
    padding: 40,
    alignItems: 'center',
  },
  emptyText: {
    fontSize: 18,
    fontWeight: '600',
    color: '#999',
    marginBottom: 10,
  },
  emptySubtext: {
    fontSize: 14,
    color: '#bbb',
    textAlign: 'center',
  },
  tabBar: {
    flexDirection: 'row',
    backgroundColor: '#fff',
    borderTopWidth: 1,
    borderTopColor: '#e0e0e0',
    paddingBottom: 10,
  },
  tab: {
    flex: 1,
    alignItems: 'center',
    paddingTop: 10,
  },
  tabActive: {
    borderTopWidth: 2,
    borderTopColor: '#007AFF',
  },
  tabIcon: {
    fontSize: 24,
    marginBottom: 5,
  },
  tabLabel: {
    fontSize: 12,
    color: '#999',
  },
  tabLabelActive: {
    color: '#007AFF',
    fontWeight: '600',
  },
});
