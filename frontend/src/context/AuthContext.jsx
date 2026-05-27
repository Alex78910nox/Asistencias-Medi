import { createContext, useContext, useState, useEffect } from 'react';
import api from '../api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [tipoUsuario, setTipoUsuario] = useState(null);
  const [doctorId, setDoctorId] = useState(null);
  const [loading, setLoading] = useState(true);

  // Restaurar sesión al cargar la página
  useEffect(() => {
    const verifySession = async () => {
      try {
        const res = await api.get('/auth/me/');
        if (res.data.authenticated) {
          setUser(res.data.user);
          // Intentar obtener tipo_usuario y doctor_id de sessionStorage
          const tipo = sessionStorage.getItem('tipoUsuario');
          const docId = sessionStorage.getItem('doctorId');
          if (tipo) setTipoUsuario(tipo);
          if (docId) setDoctorId(docId);
        } else {
          setUser(null);
          setTipoUsuario(null);
          setDoctorId(null);
        }
      } catch (error) {
        console.error('Error al verificar sesión:', error);
        setUser(null);
        setTipoUsuario(null);
        setDoctorId(null);
      } finally {
        setLoading(false);
      }
    };

    verifySession();
  }, []);

  // Verificar sesión cada 2 minutos (verificación ligera)
  useEffect(() => {
    if (loading) return;

    const sessionCheckInterval = setInterval(async () => {
      try {
        const res = await api.get('/auth/me/');
        if (!res.data.authenticated) {
          setUser(null);
          setTipoUsuario(null);
          setDoctorId(null);
          sessionStorage.removeItem('tipoUsuario');
          sessionStorage.removeItem('doctorId');
        }
      } catch (error) {
        console.error('Error al verificar sesión:', error);
      }
    }, 120000); // Verificar cada 2 minutos

    return () => clearInterval(sessionCheckInterval);
  }, [loading]);

  const loginUser = async (identifier, password) => {
    const res = await api.post('/auth/login/', { identifier, password });
    setUser(res.data.user);
    setTipoUsuario(res.data.tipo_usuario);
    setDoctorId(res.data.doctor_id);
    
    // Guardar en sessionStorage para recuperar después de refrescar
    sessionStorage.setItem('tipoUsuario', res.data.tipo_usuario);
    if (res.data.doctor_id) {
      sessionStorage.setItem('doctorId', res.data.doctor_id);
    }
    
    return res.data;
  };

  const logoutUser = async () => {
    try {
      await api.post('/auth/logout/');
    } catch {
      // La sesión puede haber expirado
    }
    setUser(null);
    setTipoUsuario(null);
    setDoctorId(null);
    sessionStorage.removeItem('tipoUsuario');
    sessionStorage.removeItem('doctorId');
  };

  return (
    <AuthContext.Provider value={{ user, tipoUsuario, doctorId, loading, loginUser, logoutUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
