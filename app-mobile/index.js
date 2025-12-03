import { registerRootComponent } from 'expo';
import { Platform } from 'react-native';

// Import the appropriate App component based on platform
const App = Platform.OS === 'web'
  ? require('./App.web').default
  : require('./App').default;

// registerRootComponent calls AppRegistry.registerComponent('main', () => App);
// It also ensures that whether you load the app in Expo Go or in a native build,
// the environment is set up appropriately
registerRootComponent(App);
