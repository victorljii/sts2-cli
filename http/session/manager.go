package session

import (
	"context"
	"sync"
	"time"

	"sts2-bridge/config"
	"sts2-bridge/engine"
	"sts2-bridge/model"
)

type Manager struct {
	mu       sync.RWMutex
	sessions map[string]*Session
	config   *config.Config
}

func NewManager(cfg *config.Config) *Manager {
	return &Manager{
		sessions: make(map[string]*Session),
		config:   cfg,
	}
}

func (m *Manager) Create(id string, gameDir string) (*Session, error) {
	if gameDir == "" {
		gameDir = m.config.GameDir
	}
	local := *m.config
	local.GameDir = gameDir
	proc, err := engine.NewProcess(local.DotnetPath, absPath(local.WorkDir, local.ProjectPath), local.WorkDir, local.GameDir)
	if err != nil {
		return nil, err
	}
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	if err := proc.WaitReady(ctx); err != nil {
		_ = proc.Kill()
		return nil, err
	}
	sess, err := NewSession(id, proc, &local)
	if err != nil {
		_ = proc.Kill()
		return nil, err
	}
	m.mu.Lock()
	m.sessions[id] = sess
	m.mu.Unlock()
	return sess, nil
}

func (m *Manager) Get(id string) (*Session, bool) {
	m.mu.RLock()
	defer m.mu.RUnlock()
	s, ok := m.sessions[id]
	return s, ok
}

func (m *Manager) Destroy(id string) error {
	m.mu.Lock()
	s, ok := m.sessions[id]
	if ok {
		delete(m.sessions, id)
	}
	m.mu.Unlock()
	if !ok {
		return nil
	}
	return s.Close()
}

func (m *Manager) Health() map[string]model.SessionHealth {
	m.mu.RLock()
	defer m.mu.RUnlock()
	out := make(map[string]model.SessionHealth, len(m.sessions))
	for id, s := range m.sessions {
		out[id] = model.SessionHealth{
			Status:    string(s.Status()),
			StepCount: s.StepCount(),
			EnginePID: s.EnginePID(),
		}
	}
	return out
}

func (m *Manager) Close() error {
	m.mu.Lock()
	ids := make([]string, 0, len(m.sessions))
	for id := range m.sessions {
		ids = append(ids, id)
	}
	m.mu.Unlock()
	var last error
	for _, id := range ids {
		if err := m.Destroy(id); err != nil {
			last = err
		}
	}
	return last
}
