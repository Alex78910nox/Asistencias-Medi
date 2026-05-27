import { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import api from '../api';

// Función para obtener fecha local en formato YYYY-MM-DD (no UTC)
function getLocalDateISO(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export default function DashboardDoctor() {
  const { user, doctorId, logoutUser } = useAuth();
  const [asistencias, setAsistencias] = useState([]);
  const [resumen, setResumen] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showChangePass, setShowChangePass] = useState(false);
  const [passForm, setPassForm] = useState({ password_actual: '', password_nuevo: '', confirm: '' });
  const [msg, setMsg] = useState(null);
  const [savingPass, setSavingPass] = useState(false);
  
  // Filtros de fecha
  const [filters, setFilters] = useState({
    fecha_desde: getLocalDateISO(),
    fecha_hasta: getLocalDateISO(),
  });

  useEffect(() => {
    cargarDatos();
  }, [doctorId]);

  const cargarDatos = async (f = filters) => {
    if (!doctorId) return;
    
    try {
      setLoading(true);
      
      // Cargar resumen (sin filtro de fecha)
      const resRes = await api.get('/doctor/resumen/');
      setResumen(resRes.data);

      // Cargar asistencias con filtro
      const params = new URLSearchParams();
      if (f.fecha_desde) params.append('fecha_desde', f.fecha_desde);
      if (f.fecha_hasta) params.append('fecha_hasta', f.fecha_hasta);
      
      const asistRes = await api.get(`/doctor/asistencias/?${params}`);
      setAsistencias(asistRes.data.asistencias);
    } catch (error) {
      console.error('Error al cargar datos:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleFiltrar = (e) => {
    e.preventDefault();
    cargarDatos(filters);
  };

  const handleHoy = () => {
    const hoy = getLocalDateISO();
    const nuevosFiltros = { fecha_desde: hoy, fecha_hasta: hoy };
    setFilters(nuevosFiltros);
    cargarDatos(nuevosFiltros);
  };

  const formatearFecha = (fecha) => {
    // Parsear como YYYY-MM-DD (sin tiempo)
    if (typeof fecha === 'string') {
      // Si es string formato "2026-05-26", convertir a Date sin UTC
      const [year, month, day] = fecha.split('-');
      const dateObj = new Date(year, month - 1, day);
      return dateObj.toLocaleDateString('es-ES', { 
        weekday: 'short',
        year: 'numeric', 
        month: '2-digit', 
        day: '2-digit' 
      });
    }
    // Si es objeto Date
    return new Date(fecha).toLocaleDateString('es-ES', { 
      weekday: 'short',
      year: 'numeric', 
      month: '2-digit', 
      day: '2-digit' 
    });
  };

  const formatearHora = (fecha) => {
    if (!fecha) return '-';
    return new Date(fecha).toLocaleTimeString('es-ES', {
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const handleCambiarPassword = async (e) => {
    e.preventDefault();
    setMsg(null);

    if (!passForm.password_actual || !passForm.password_nuevo || !passForm.confirm) {
      setMsg({ type: 'danger', text: 'Todos los campos son requeridos.' });
      return;
    }

    if (passForm.password_nuevo !== passForm.confirm) {
      setMsg({ type: 'danger', text: 'Las contraseñas no coinciden.' });
      return;
    }

    if (passForm.password_nuevo.length < 6) {
      setMsg({ type: 'danger', text: 'La contraseña debe tener al menos 6 caracteres.' });
      return;
    }

    setSavingPass(true);
    try {
      await api.put('/doctor/cambiar-password/', {
        password_actual: passForm.password_actual,
        password_nuevo: passForm.password_nuevo,
      });
      setMsg({ type: 'success', text: 'Contraseña actualizada correctamente.' });
      setPassForm({ password_actual: '', password_nuevo: '', confirm: '' });
      setTimeout(() => setShowChangePass(false), 2000);
    } catch (err) {
      setMsg({ type: 'danger', text: err.response?.data?.error || 'Error al cambiar contraseña.' });
    } finally {
      setSavingPass(false);
    }
  };

  const handleLogout = async () => {
    await logoutUser();
    window.location.href = '/login';
  };

  if (loading) {
    return (
      <div className="d-flex justify-content-center align-items-center" style={{ height: '60vh' }}>
        <div className="spinner-border" role="status"></div>
      </div>
    );
  }

  return (
    <div className="container-fluid py-4">
      {/* Header */}
      <div className="row mb-4">
        <div className="col-md-8">
          <div>
            <h1 style={{ color: '#1a1f71' }} className="fw-bold">
              {resumen?.doctor?.nombres} {resumen?.doctor?.apellidos}
            </h1>
            <p className="text-muted">
              <i className="bi bi-briefcase me-1"></i>
              {resumen?.doctor?.especialidad || 'Especialidad N/A'}
            </p>
          </div>
        </div>
        <div className="col-md-4 text-end">
          <button 
            onClick={() => setShowChangePass(true)} 
            className="btn btn-sm btn-outline-primary me-2">
            <i className="bi bi-key me-1"></i>Cambiar Contraseña
          </button>
          <button onClick={handleLogout} className="btn btn-sm btn-outline-danger">
            <i className="bi bi-box-arrow-right me-1"></i>Cerrar Sesión
          </button>
        </div>
      </div>

      {/* Stats */}
      {resumen && (
        <div className="row mb-4 g-3">
          <div className="col-md-4">
            <div className="card text-center border-0" style={{ background: 'rgba(26,31,113,0.08)' }}>
              <div className="card-body">
                <h3 style={{ color: '#1a1f71' }} className="fw-bold">{resumen.total_registros}</h3>
                <small className="text-muted">Total de días registrados</small>
              </div>
            </div>
          </div>
          <div className="col-md-4">
            <div className="card text-center border-0" style={{ background: 'rgba(34,197,94,0.08)' }}>
              <div className="card-body">
                <h3 style={{ color: '#22c55e' }} className="fw-bold">{resumen.dias_con_entrada}</h3>
                <small className="text-muted">Entradas registradas</small>
              </div>
            </div>
          </div>
          <div className="col-md-4">
            <div className="card text-center border-0" style={{ background: 'rgba(239,68,68,0.08)' }}>
              <div className="card-body">
                <h3 style={{ color: '#ef4444' }} className="fw-bold">{resumen.dias_con_salida}</h3>
                <small className="text-muted">Salidas registradas</small>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Filtro de Fechas */}
      <div className="card mb-4">
        <div className="card-body">
          <form onSubmit={handleFiltrar} className="row g-3 align-items-end">
            <div className="col-md-5">
              <label className="form-label fw-semibold text-muted">Desde</label>
              <input 
                type="date" 
                className="form-control" 
                value={filters.fecha_desde}
                onChange={(e) => setFilters({...filters, fecha_desde: e.target.value})}
              />
            </div>
            <div className="col-md-5">
              <label className="form-label fw-semibold text-muted">Hasta</label>
              <input 
                type="date" 
                className="form-control" 
                value={filters.fecha_hasta}
                onChange={(e) => setFilters({...filters, fecha_hasta: e.target.value})}
              />
            </div>
            <div className="col-md-2 d-flex gap-2">
              <button type="submit" className="btn btn-sm btn-primary w-100">
                <i className="bi bi-search me-1"></i>Filtrar
              </button>
              <button type="button" onClick={handleHoy} className="btn btn-sm btn-outline-secondary">
                <i className="bi bi-calendar-today me-1"></i>Hoy
              </button>
            </div>
          </form>
        </div>
      </div>

      {/* Tabla de Asistencias */}
      <div className="card">
        <div className="card-header" style={{ backgroundColor: '#1a1f71' }}>
          <h5 className="mb-0 text-white">
            <i className="bi bi-calendar-check me-2"></i>Reporte de Asistencia
          </h5>
        </div>
        <div className="card-body p-0">
          {asistencias.length === 0 ? (
            <div className="p-4 text-center text-muted">
              <i className="bi bi-inbox fs-1 d-block mb-2"></i>
              No hay registros en el rango de fechas seleccionado
            </div>
          ) : (
            <div className="table-responsive">
              <table className="table table-sm table-hover mb-0">
                <thead style={{ backgroundColor: '#f8f9fa' }}>
                  <tr>
                    <th style={{ color: '#1a1f71' }}>Fecha</th>
                    <th style={{ color: '#1a1f71' }}>Asignatura</th>
                    <th style={{ color: '#1a1f71' }}>Horario Esperado</th>
                    <th style={{ color: '#1a1f71' }}>Entrada Registrada</th>
                    <th style={{ color: '#1a1f71' }}>Salida Registrada</th>
                    <th style={{ color: '#1a1f71' }}>Estado</th>
                  </tr>
                </thead>
                <tbody>
                  {asistencias.map((asistencia) => (
                    <tr key={asistencia.id}>
                      <td><strong>{formatearFecha(asistencia.fecha)}</strong></td>
                      <td>
                        {asistencia.asignatura ? (
                          <span className="badge bg-warning bg-opacity-25 text-dark">
                            {asistencia.asignatura}
                          </span>
                        ) : (
                          <span className="text-muted small">Sin asignatura</span>
                        )}
                      </td>
                      <td>
                        {asistencia.horario_esperado_entrada && asistencia.horario_esperado_salida ? (
                          <span className="badge bg-info bg-opacity-10 text-info">
                            {asistencia.horario_esperado_entrada.slice(0, 5)} - {asistencia.horario_esperado_salida.slice(0, 5)}
                          </span>
                        ) : '-'}
                      </td>
                      <td>
                        {asistencia.firmo_entrada ? (
                          <span className="badge bg-success">
                            {formatearHora(asistencia.hora_entrada)}
                          </span>
                        ) : (
                          <span className="badge bg-secondary">Pendiente</span>
                        )}
                      </td>
                      <td>
                        {asistencia.firmo_salida ? (
                          <span className="badge bg-success">
                            {formatearHora(asistencia.hora_salida)}
                          </span>
                        ) : (
                          <span className="badge bg-secondary">Pendiente</span>
                        )}
                      </td>
                      <td>
                        <div className="d-flex gap-2">
                          <span className={`badge ${asistencia.firmo_entrada ? 'bg-success' : 'bg-danger'}`}>
                            {asistencia.firmo_entrada ? '✓ Entrada' : '✗ Entrada'}
                          </span>
                          <span className={`badge ${asistencia.firmo_salida ? 'bg-success' : 'bg-danger'}`}>
                            {asistencia.firmo_salida ? '✓ Salida' : '✗ Salida'}
                          </span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* Modal Cambiar Contraseña */}
      {showChangePass && (
        <div className="modal show d-block" style={{ background: 'rgba(0,0,0,0.5)' }} onClick={() => !savingPass && setShowChangePass(false)}>
          <div className="modal-dialog modal-dialog-centered" onClick={(e) => e.stopPropagation()}>
            <div className="modal-content">
              <div className="modal-header border-0">
                <h5 className="modal-title fw-bold">
                  <i className="bi bi-key me-2"></i>Cambiar Contraseña
                </h5>
                <button type="button" className="btn-close" onClick={() => setShowChangePass(false)} disabled={savingPass}></button>
              </div>
              <div className="modal-body">
                {msg && (
                  <div className={`alert alert-${msg.type} py-2 mb-3`}>
                    <i className="bi bi-info-circle me-1"></i>{msg.text}
                  </div>
                )}

                <form onSubmit={handleCambiarPassword}>
                  <div className="mb-3">
                    <label className="form-label fw-semibold">Contraseña Actual</label>
                    <input 
                      type="password" 
                      className="form-control" 
                      value={passForm.password_actual}
                      onChange={(e) => setPassForm({...passForm, password_actual: e.target.value})}
                      required
                    />
                  </div>

                  <div className="mb-3">
                    <label className="form-label fw-semibold">Contraseña Nueva</label>
                    <input 
                      type="password" 
                      className="form-control" 
                      value={passForm.password_nuevo}
                      onChange={(e) => setPassForm({...passForm, password_nuevo: e.target.value})}
                      required
                    />
                    <small className="text-muted">Mínimo 6 caracteres</small>
                  </div>

                  <div className="mb-3">
                    <label className="form-label fw-semibold">Confirmar Contraseña</label>
                    <input 
                      type="password" 
                      className="form-control" 
                      value={passForm.confirm}
                      onChange={(e) => setPassForm({...passForm, confirm: e.target.value})}
                      required
                    />
                  </div>

                  <div className="d-flex gap-2">
                    <button type="button" className="btn btn-secondary" onClick={() => setShowChangePass(false)} disabled={savingPass}>
                      Cancelar
                    </button>
                    <button type="submit" className="btn btn-primary fw-bold" disabled={savingPass}>
                      {savingPass ? <><span className="spinner-border spinner-border-sm me-2"></span>Guardando...</> : 'Cambiar Contraseña'}
                    </button>
                  </div>
                </form>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
