package engine

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"time"
)

type HealthChecker struct {
	process        *Process
	commandTimeout time.Duration
	onStuck        func(error)
}

func NewHealthChecker(p *Process, timeout time.Duration, onStuck func(error)) *HealthChecker {
	return &HealthChecker{
		process:        p,
		commandTimeout: timeout,
		onStuck:        onStuck,
	}
}

func (h *HealthChecker) SendWithTimeout(cmd map[string]any) (json.RawMessage, error) {
	ctx, cancel := context.WithTimeout(context.Background(), h.commandTimeout)
	defer cancel()
	raw, err := h.process.Send(ctx, cmd)
	if err != nil {
		if errors.Is(err, context.DeadlineExceeded) {
			stuckErr := fmt.Errorf("command timed out after %s: %w", h.commandTimeout, err)
			if h.onStuck != nil {
				h.onStuck(stuckErr)
			}
			return nil, stuckErr
		}
		return nil, err
	}
	return raw, nil
}

func (h *HealthChecker) IsHealthy() bool {
	return h.process.IsAlive()
}
