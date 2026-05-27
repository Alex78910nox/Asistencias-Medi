import { useEffect, useState } from 'react';
import api from '../api';

const DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];

const diaSemanaActual = () => (new Date().getDay() + 6) % 7;

export default function GestionarDoctores() {
  const [doctores, setDoctores] = useState([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState(null);

  // Formulario unificado doctor + usuario
  const [form, setForm] = useState({ 
    nombres: '', 
    apellidos: '', 
    ci: '', 
    especialidad: '', 
    activo: true,
    // Datos de acceso
    username: '',
    email: '',
    password: '',
    password_confirm: '',
    user_id: null,
  });
  const [editId, setEditId] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  // Horarios
  const [horarioDoctor, setHorarioDoctor] = useState(null);
  const [horarios, setHorarios] = useState([]);
  const [horarioForm, setHorarioForm] = useState({ dia_semana: diaSemanaActual(), hora_entrada_esperada: '', hora_salida_esperada: '', asignatura: '' });
  const [editingHorario, setEditingHorario] = useState(null);
  const [editingHorarioForm, setEditingHorarioForm] = useState({ dia_semana: '', hora_entrada_esperada: '', hora_salida_esperada: '', asignatura: '' });

  useEffect(() => { 
    fetchDoctores();
  }, []);

  const fetchDoctores = async () => {
    try {
      const res = await api.get('/doctores/');
      setDoctores(res.data);
    } catch (err) { console.error(err); }
    finally { setLoading(false); }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      // Validar contraseñas
      if (form.password && form.password !== form.password_confirm) {
        setMsg({ type: 'danger', text: 'Las contraseñas no coinciden.' });
        return;
      }

      // Datos del doctor
      const doctorData = {
        nombres: form.nombres,
        apellidos: form.apellidos,
        ci: form.ci,
        especialidad: form.especialidad,
        activo: form.activo,
      };

      // CREAR NUEVO DOCTOR
      if (!editId) {
        let userId = null;

        // Si ingresa datos de usuario, crear usuario primero
        if (form.username && form.password) {
          try {
            const userRes = await api.post('/admins/crear/', {
              username: form.username,
              email: form.email,
              password: form.password,
              password2: form.password_confirm,
            });
            userId = userRes.data.id;
          } catch (err) {
            setMsg({ type: 'danger', text: err.response?.data?.error || 'Error al crear usuario.' });
            return;
          }
        }

        // Crear doctor
        const doctorRes = await api.post('/doctores/crear/', doctorData);
        
        // Asignar usuario si se creó
        if (userId && doctorRes.data?.id) {
          await api.post(`/doctores/${doctorRes.data.id}/asignar-usuario/`, { user_id: userId });
          setMsg({ type: 'success', text: '✅ Doctor y usuario creados.' });
        } else {
          setMsg({ type: 'success', text: '✅ Doctor creado.' });
        }
      } 
      // EDITAR DOCTOR EXISTENTE
      else {
        // Actualizar doctor
        await api.put(`/doctores/${editId}/editar/`, doctorData);

        // Si tiene usuario y modificó datos de acceso
        if (form.user_id && (form.username || form.password || form.email)) {
          try {
            const updateData = {};
            if (form.username) updateData.username = form.username;
            if (form.email) updateData.email = form.email;
            if (form.password) {
              updateData.password = form.password;
              updateData.password2 = form.password_confirm;
            }
            
            if (Object.keys(updateData).length > 0) {
              await api.put(`/admins/${form.user_id}/editar/`, updateData);
            }
          } catch (err) {
            setMsg({ type: 'danger', text: err.response?.data?.error || 'Error al actualizar usuario.' });
            return;
          }
        }
        // Si no tiene usuario pero ingresa datos, crear nuevo usuario
        else if (!form.user_id && form.username && form.password) {
          try {
            const userRes = await api.post('/admins/crear/', {
              username: form.username,
              email: form.email,
              password: form.password,
              password2: form.password_confirm,
            });
            await api.post(`/doctores/${editId}/asignar-usuario/`, { user_id: userRes.data.id });
          } catch (err) {
            setMsg({ type: 'danger', text: err.response?.data?.error || 'Error al crear usuario.' });
            return;
          }
        }

        setMsg({ type: 'success', text: '✅ Doctor actualizado.' });
      }

      setShowForm(false);
      setEditId(null);
      setForm({ 
        nombres: '', 
        apellidos: '', 
        ci: '', 
        especialidad: '', 
        activo: true,
        username: '',
        email: '',
        password: '',
        password_confirm: '',
        user_id: null,
      });
      setShowPassword(false);
      fetchDoctores();
    } catch (err) {
      setMsg({ type: 'danger', text: err.response?.data?.error || 'Error al guardar.' });
    }
  };

  const handleEdit = (d) => {
    setForm({ 
      nombres: d.nombres, 
      apellidos: d.apellidos, 
      ci: d.ci, 
      especialidad: d.especialidad || '', 
      activo: d.activo,
      username: d.usuario || '',
      email: d.email || '',
      password: '',
      password_confirm: '',
      user_id: d.user_id || null,
    });
    setShowPassword(false);
    setEditId(d.id);
    setShowForm(true);
  };

  const handleToggleActivo = async (doctor) => {
    const nuevoEstado = !doctor.activo;
    const accion = nuevoEstado ? 'activar' : 'desactivar';
    if (!confirm(`¿${nuevoEstado ? 'Activar' : 'Desactivar'} al Dr(a). ${doctor.nombres} ${doctor.apellidos}?`)) return;
    try {
      await api.put(`/doctores/${doctor.id}/editar/`, {
        nombres: doctor.nombres,
        apellidos: doctor.apellidos,
        ci: doctor.ci,
        especialidad: doctor.especialidad || '',
        activo: nuevoEstado,
      });
      setMsg({ type: 'success', text: `Doctor ${accion === 'activar' ? 'activado' : 'desactivado'} correctamente.` });
      fetchDoctores();
    } catch (err) {
      setMsg({ type: 'danger', text: err.response?.data?.error || `Error al ${accion}.` });
    }
  };

  // Horarios
  const openHorarios = async (doctor) => {
    setHorarioDoctor(doctor);
    setHorarioForm({ dia_semana: diaSemanaActual(), hora_entrada_esperada: '', hora_salida_esperada: '', asignatura: '' });
    try {
      const res = await api.get(`/doctores/${doctor.id}/horarios/`);
      setHorarios(res.data);
    } catch (err) { console.error(err); }
  };

  const addHorario = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/doctores/${horarioDoctor.id}/horarios/crear/`, horarioForm);
      setHorarioForm({ dia_semana: diaSemanaActual(), hora_entrada_esperada: '', hora_salida_esperada: '', asignatura: '' });
      const res = await api.get(`/doctores/${horarioDoctor.id}/horarios/`);
      setHorarios(res.data);
      fetchDoctores();
    } catch (err) {
      alert(err.response?.data?.error || 'Error al agregar horario.');
    }
  };

  const deleteHorario = async (id) => {
    try {
      await api.delete(`/horarios/${id}/eliminar/`);
      const res = await api.get(`/doctores/${horarioDoctor.id}/horarios/`);
      setHorarios(res.data);
      fetchDoctores();
    } catch (err) {
      alert(err.response?.data?.error || 'Error al eliminar horario.');
    }
  };

  const startEditingHorario = (horario) => {
    setEditingHorario(horario.id);
    setEditingHorarioForm({
      dia_semana: horario.dia_semana,
      hora_entrada_esperada: horario.hora_entrada_esperada,
      hora_salida_esperada: horario.hora_salida_esperada,
      asignatura: horario.asignatura || '',
    });
  };

  const saveEditHorario = async (horarioId) => {
    try {
      await api.put(`/horarios/${horarioId}/editar/`, editingHorarioForm);
      setEditingHorario(null);
      const res = await api.get(`/doctores/${horarioDoctor.id}/horarios/`);
      setHorarios(res.data);
      fetchDoctores();
    } catch (err) {
      alert(err.response?.data?.error || 'Error al actualizar horario.');
    }
  };

  const cancelEditingHorario = () => {
    setEditingHorario(null);
    setEditingHorarioForm({ dia_semana: '', hora_entrada_esperada: '', hora_salida_esperada: '', asignatura: '' });
  };

  if (loading) return <div className="d-flex justify-content-center py-5"><div className="spinner-border text-primary"></div></div>;

  return (
    <>
      <div className="d-flex justify-content-between align-items-center mb-4 flex-wrap gap-3">
        <div>
          <h2 className="fw-bold mb-0" style={{ color: '#1a1f71' }}>
            <i className="bi bi-person-badge me-2"></i>Gestión de Doctores
          </h2>
          <p className="text-muted mb-0">Agregar, editar, eliminar doctores y gestionar horarios</p>
        </div>
        <button className="btn text-white" style={{ background: '#1a1f71' }}
          onClick={() => { 
            setShowForm(true); 
            setEditId(null); 
            setForm({ 
              nombres: '', 
              apellidos: '', 
              ci: '', 
              especialidad: '', 
              activo: true,
              username: '',
              email: '',
              password: '',
              password_confirm: '',
              user_id: null,
            });
            setShowPassword(false);
          }}>
          <i className="bi bi-person-plus me-1"></i>Nuevo Doctor
        </button>
      </div>

      {msg && (
        <div className={`alert alert-${msg.type} alert-dismissible fade show`}>
          {msg.text}
          <button className="btn-close" onClick={() => setMsg(null)}></button>
        </div>
      )}

      {/* Lista */}
      <div className="row g-3">
        {doctores.map((d) => (
          <div key={d.id} className="col-md-6 col-lg-4">
            <div className="card p-3" style={{ borderLeft: '4px solid #1a1f71' }}>
              <div className="d-flex align-items-center mb-2">
                <div className="rounded-circle d-flex align-items-center justify-content-center me-3"
                  style={{ width: 45, height: 45, background: 'rgba(26,31,113,0.1)' }}>
                  <i className="bi bi-person-fill fs-5" style={{ color: '#1a1f71' }}></i>
                </div>
                <div className="flex-grow-1">
                  <h6 className="mb-0 fw-bold">{d.apellidos} {d.nombres}</h6>
                  <small className="text-muted">ID: {d.id} | CI: {d.ci}</small>
                </div>
                <span className={`badge ${d.activo ? 'bg-success' : 'bg-danger'}`}>
                  {d.activo ? 'Activo' : 'Inactivo'}
                </span>
              </div>
              {d.especialidad && (
                <div className="mb-2">
                  <small className="text-muted"><i className="bi bi-bookmark-star me-1"></i>{d.especialidad}</small>
                </div>
              )}
              {/* Usuario asignado */}
              <div className="mb-2 p-2 bg-light rounded">
                <small className="d-block fw-semibold mb-1"><i className="bi bi-lock me-1"></i>Datos de Acceso:</small>
                {d.usuario ? (
                  <div>
                    <small className="text-success fw-bold d-block">
                      <strong>Usuario:</strong> {d.usuario}
                    </small>
                    <small className="text-muted d-block">
                      <strong>Email:</strong> {d.email || 'No asignado'}
                    </small>
                  </div>
                ) : (
                  <small className="text-danger fw-bold">
                    ❌ Sin usuario asignado
                  </small>
                )}
              </div>
              {/* Mostrar horarios resumidos */}
              {d.horarios?.length > 0 && (
                <div className="mb-2">
                  <small className="text-muted"><i className="bi bi-clock me-1"></i>Horarios:</small>
                  <div className="d-flex flex-wrap gap-1 mt-1">
                    {d.horarios.map((h) => (
                      <span key={h.id} className="badge bg-light text-dark" style={{ fontSize: '0.7rem' }}>
                        {DIAS[h.dia_semana]?.slice(0, 3)} {h.hora_entrada_esperada?.slice(0, 5)}-{h.hora_salida_esperada?.slice(0, 5)} {h.asignatura ? `(${h.asignatura})` : ''}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              <hr className="my-2" />
              <div className="d-flex gap-2">
                <button className="btn btn-sm btn-outline-primary flex-fill" onClick={() => handleEdit(d)}>
                  <i className="bi bi-pencil me-1"></i>Editar
                </button>
                <button className="btn btn-sm btn-outline-success" onClick={() => openHorarios(d)}>
                  <i className="bi bi-clock me-1"></i>Horarios
                </button>
                <button className={`btn btn-sm ${d.activo ? 'btn-outline-danger' : 'btn-outline-success'}`} onClick={() => handleToggleActivo(d)}
                  title={d.activo ? 'Desactivar doctor' : 'Activar doctor'}>
                  <i className={`bi ${d.activo ? 'bi-person-dash' : 'bi-person-check'}`}></i>
                </button>
              </div>
            </div>
          </div>
        ))}
        {doctores.length === 0 && (
          <div className="col-12">
            <div className="alert alert-info text-center">No hay doctores registrados.</div>
          </div>
        )}
      </div>

      {/* Modal Crear/Editar Doctor */}
      {showForm && (
        <div className="modal show d-block" style={{ background: 'rgba(0,0,0,0.5)' }} onClick={() => setShowForm(false)}>
          <div className="modal-dialog modal-dialog-centered" onClick={(e) => e.stopPropagation()}>
            <div className="modal-content">
              <div className="modal-header text-white" style={{ background: '#1a1f71' }}>
                <h6 className="modal-title fw-bold">
                  <i className={`bi ${editId ? 'bi-pencil' : 'bi-person-plus'} me-2`}></i>
                  {editId ? 'Editar Doctor' : 'Nuevo Doctor'}
                </h6>
                <button className="btn-close btn-close-white" onClick={() => setShowForm(false)}></button>
              </div>
              <form onSubmit={handleSubmit}>
                <div className="modal-body">
                  <h6 className="mb-3 fw-bold" style={{ color: '#1a1f71' }}>📋 Información Personal</h6>
                  <div className="mb-3">
                    <label className="form-label fw-semibold">Nombres <span className="text-danger">*</span></label>
                    <input type="text" className="form-control" value={form.nombres} required
                      onChange={(e) => setForm({ ...form, nombres: e.target.value })} />
                  </div>
                  <div className="mb-3">
                    <label className="form-label fw-semibold">Apellidos <span className="text-danger">*</span></label>
                    <input type="text" className="form-control" value={form.apellidos} required
                      onChange={(e) => setForm({ ...form, apellidos: e.target.value })} />
                  </div>
                  <div className="mb-3">
                    <label className="form-label fw-semibold">C.I. <span className="text-danger">*</span></label>
                    <input type="text" className="form-control" value={form.ci} required
                      onChange={(e) => setForm({ ...form, ci: e.target.value })} />
                  </div>
                  <div className="mb-3">
                    <label className="form-label fw-semibold">Especialidad</label>
                    <input type="text" className="form-control" value={form.especialidad}
                      onChange={(e) => setForm({ ...form, especialidad: e.target.value })} placeholder="Ej: Cardiología" />
                  </div>

                  <hr className="my-4" />

                  <h6 className="mb-3 fw-bold" style={{ color: '#1a1f71' }}>Datos de Acceso (Login)</h6>
                  
                  <div className="mb-3">
                    <label className="form-label fw-semibold">Usuario</label>
                    <input type="text" className="form-control" value={form.username}
                      placeholder={editId && !form.user_id ? "Crear nuevo usuario..." : "Ej: dr_juan"}
                      onChange={(e) => setForm({ ...form, username: e.target.value })} />
                    {editId && !form.user_id && <small className="text-muted d-block mt-1">Deja vacío si no deseas crear usuario</small>}
                  </div>

                  <div className="mb-3">
                    <label className="form-label fw-semibold">Email</label>
                    <input type="email" className="form-control" value={form.email}
                      placeholder="correo@hospital.com"
                      onChange={(e) => setForm({ ...form, email: e.target.value })} />
                  </div>

                  <div className="mb-3">
                    <label className="form-label fw-semibold">Contraseña {!editId && <span className="text-danger">*</span>}</label>
                    <div className="input-group">
                      <input type={showPassword ? "text" : "password"} className="form-control" value={form.password}
                        placeholder={editId && form.user_id ? "Dejar vacío para no cambiar" : "Contraseña"}
                        onChange={(e) => setForm({ ...form, password: e.target.value })} />
                      <button type="button" className="btn btn-outline-secondary" 
                        onClick={() => setShowPassword(!showPassword)}>
                        <i className={`bi ${showPassword ? 'bi-eye-slash' : 'bi-eye'}`}></i>
                      </button>
                    </div>
                    {editId && form.user_id && <small className="text-muted d-block mt-1">Dejar vacío para mantener la contraseña actual</small>}
                  </div>

                  <div className="mb-3">
                    <label className="form-label fw-semibold">Confirmar Contraseña {!editId && <span className="text-danger">*</span>}</label>
                    <input type="password" className="form-control" value={form.password_confirm}
                      placeholder={editId && form.user_id ? "Dejar vacío para no cambiar" : "Repite la contraseña"}
                      onChange={(e) => setForm({ ...form, password_confirm: e.target.value })} />
                  </div>

                  {editId && !form.user_id && (
                    <div className="alert alert-info small mb-3">
                      <i className="bi bi-info-circle me-2"></i>
                      Este doctor no tiene usuario. Ingresa datos arriba para crear uno.
                    </div>
                  )}

                  <hr className="my-4" />

                  <div className="form-check form-switch">
                    <input className="form-check-input" type="checkbox" id="activo" checked={form.activo}
                      onChange={(e) => setForm({ ...form, activo: e.target.checked })} />
                    <label className="form-check-label fw-semibold" htmlFor="activo">Doctor activo</label>
                  </div>
                </div>
                <div className="modal-footer">
                  <button type="button" className="btn btn-secondary" onClick={() => setShowForm(false)}>Cancelar</button>
                  <button type="submit" className="btn text-white" style={{ background: '#1a1f71' }}>
                    <i className="bi bi-check-lg me-1"></i>{editId ? 'Guardar Cambios' : 'Crear Doctor'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* Modal Horarios */}
      {horarioDoctor && (
        <div className="modal show d-block" style={{ background: 'rgba(0,0,0,0.5)' }} onClick={() => setHorarioDoctor(null)}>
          <div className="modal-dialog modal-dialog-centered modal-lg" onClick={(e) => e.stopPropagation()}>
            <div className="modal-content">
              <div className="modal-header text-white" style={{ background: '#16a34a' }}>
                <h6 className="modal-title fw-bold">
                  <i className="bi bi-clock me-2"></i>
                  Horarios — Dr(a). {horarioDoctor.nombres} {horarioDoctor.apellidos}
                </h6>
                <button className="btn-close btn-close-white" onClick={() => setHorarioDoctor(null)}></button>
              </div>
              <div className="modal-body">
                {/* Agregar horario */}
                <form onSubmit={addHorario} className="row g-2 mb-3 align-items-end">
                  <div className="col-md-2">
                    <label className="form-label fw-semibold">Día</label>
                    <select className="form-select" value={horarioForm.dia_semana}
                      onChange={(e) => setHorarioForm({ ...horarioForm, dia_semana: parseInt(e.target.value) })}>
                      {DIAS.map((d, i) => <option key={i} value={i}>{d}</option>)}
                    </select>
                  </div>
                  <div className="col-md-2">
                    <label className="form-label fw-semibold">Entrada</label>
                    <input type="time" className="form-control" value={horarioForm.hora_entrada_esperada} required
                      onChange={(e) => setHorarioForm({ ...horarioForm, hora_entrada_esperada: e.target.value })} />
                  </div>
                  <div className="col-md-2">
                    <label className="form-label fw-semibold">Salida</label>
                    <input type="time" className="form-control" value={horarioForm.hora_salida_esperada} required
                      onChange={(e) => setHorarioForm({ ...horarioForm, hora_salida_esperada: e.target.value })} />
                  </div>
                  <div className="col-md-4">
                    <label className="form-label fw-semibold">Asignatura/Materia</label>
                    <input type="text" className="form-control" placeholder="Ej: Cardiología" 
                      value={horarioForm.asignatura}
                      onChange={(e) => setHorarioForm({ ...horarioForm, asignatura: e.target.value })} />
                  </div>
                  <div className="col-md-2">
                    <button type="submit" className="btn text-white w-100" style={{ background: '#16a34a' }}>
                      <i className="bi bi-plus-lg me-1"></i>Agregar
                    </button>
                  </div>
                </form>

                <p className="text-muted mb-2"><small>Un doctor puede tener <strong>varios turnos el mismo día</strong>.</small></p>

                {/* Lista de horarios */}
                <table className="table table-sm">
                  <thead>
                    <tr>
                      <th>Día</th>
                      <th>Entrada</th>
                      <th>Salida</th>
                      <th>Asignatura</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {horarios.length === 0 ? (
                      <tr><td colSpan="5" className="text-center text-muted">Sin horarios asignados</td></tr>
                    ) : (
                      horarios.map((h) => (
                        <tr key={h.id}>
                          {editingHorario === h.id ? (
                            <>
                              <td>
                                <select className="form-select form-select-sm" value={editingHorarioForm.dia_semana}
                                  onChange={(e) => setEditingHorarioForm({ ...editingHorarioForm, dia_semana: parseInt(e.target.value) })}>
                                  {DIAS.map((d, i) => <option key={i} value={i}>{d}</option>)}
                                </select>
                              </td>
                              <td>
                                <input type="time" className="form-control form-control-sm" value={editingHorarioForm.hora_entrada_esperada}
                                  onChange={(e) => setEditingHorarioForm({ ...editingHorarioForm, hora_entrada_esperada: e.target.value })} />
                              </td>
                              <td>
                                <input type="time" className="form-control form-control-sm" value={editingHorarioForm.hora_salida_esperada}
                                  onChange={(e) => setEditingHorarioForm({ ...editingHorarioForm, hora_salida_esperada: e.target.value })} />
                              </td>
                              <td>
                                <input type="text" className="form-control form-control-sm" placeholder="Ej: Cardiología"
                                  value={editingHorarioForm.asignatura}
                                  onChange={(e) => setEditingHorarioForm({ ...editingHorarioForm, asignatura: e.target.value })} />
                              </td>
                              <td>
                                <button className="btn btn-sm btn-outline-success me-1" onClick={() => saveEditHorario(h.id)}
                                  title="Guardar">
                                  <i className="bi bi-check-lg"></i>
                                </button>
                                <button className="btn btn-sm btn-outline-secondary" onClick={cancelEditingHorario}
                                  title="Cancelar">
                                  <i className="bi bi-x-lg"></i>
                                </button>
                              </td>
                            </>
                          ) : (
                            <>
                              <td><span className="badge bg-primary">{DIAS[h.dia_semana]}</span></td>
                              <td>{h.hora_entrada_esperada?.slice(0, 5)}</td>
                              <td>{h.hora_salida_esperada?.slice(0, 5)}</td>
                              <td>
                                {h.asignatura ? (
                                  <small className="badge bg-warning bg-opacity-25 text-dark">{h.asignatura}</small>
                                ) : (
                                  <small className="text-muted">-</small>
                                )}
                              </td>
                              <td>
                                <button className="btn btn-sm btn-outline-warning me-1" onClick={() => startEditingHorario(h)}
                                  title="Editar">
                                  <i className="bi bi-pencil"></i>
                                </button>
                                <button className="btn btn-sm btn-outline-danger" onClick={() => deleteHorario(h.id)}
                                  title="Eliminar">
                                  <i className="bi bi-trash"></i>
                                </button>
                              </td>
                            </>
                          )}
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
