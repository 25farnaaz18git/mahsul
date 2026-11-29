// Public web application identifiers from the registered maḥṣūl Firebase app.
const env = import.meta.env;
export const webConfig = {
  apiKey:
    env.VITE_FIREBASE_API_KEY || "AIzaSyDv0NMYSfJ0TPy0wdPJ69uvMS_JdubDyhs",
  authDomain: env.VITE_FIREBASE_AUTH_DOMAIN || "mahsul-d3f9d.firebaseapp.com",
  projectId: env.VITE_FIREBASE_PROJECT_ID || "mahsul-d3f9d",
  appId: env.VITE_FIREBASE_APP_ID || "1:38384165681:web:8719e8276487f6d3914610",
};
