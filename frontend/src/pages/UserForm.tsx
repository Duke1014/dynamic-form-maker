import { useState } from 'react';
import Form from './Form';
import LoginScreen from './LoginScreen';

export default function UserForm() {
  const [userEmail, setUserEmail] = useState<string | null>(null);

  const handleLogin = (email: string) => {
    setUserEmail(email);
  };

  if (!userEmail) {
    return <LoginScreen onLogin={handleLogin} />;
  }

  return <Form email={userEmail} />
}