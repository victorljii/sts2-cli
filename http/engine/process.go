package engine

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"strings"
	"sync"
	"syscall"
	"time"
)

type Process struct {
	cmd       *exec.Cmd
	stdin     io.WriteCloser
	stdout    *bufio.Reader
	mu        sync.Mutex
	sendMu    sync.Mutex
	ready     chan struct{}
	readyOnce sync.Once
	done      chan error
	exitDone  chan struct{}
	exitMu    sync.Mutex
	exitErr   error
	pid       int
	pending   []string
}

func NewProcess(dotnetPath, projectPath, workDir, gameDir string) (*Process, error) {
	cmd := exec.Command(dotnetPath, "run", "--project", projectPath)
	cmd.Dir = workDir
	cmd.Env = append(os.Environ(), "STS2_GAME_DIR="+gameDir)

	stdin, err := cmd.StdinPipe()
	if err != nil {
		return nil, fmt.Errorf("stdin pipe: %w", err)
	}
	stdoutPipe, err := cmd.StdoutPipe()
	if err != nil {
		_ = stdin.Close()
		return nil, fmt.Errorf("stdout pipe: %w", err)
	}
	cmd.Stderr = os.Stderr

	p := &Process{
		cmd:      cmd,
		stdin:    stdin,
		stdout:   bufio.NewReader(stdoutPipe),
		ready:    make(chan struct{}),
		done:     make(chan error, 1),
		exitDone: make(chan struct{}),
	}

	if err := cmd.Start(); err != nil {
		_ = stdin.Close()
		return nil, fmt.Errorf("start process: %w", err)
	}
	p.pid = cmd.Process.Pid

	go func() {
		err := cmd.Wait()
		p.exitMu.Lock()
		p.exitErr = err
		p.exitMu.Unlock()
		close(p.exitDone)
		p.done <- err
	}()

	go p.readUntilReady()

	return p, nil
}

func (p *Process) readUntilReady() {
	for {
		line, err := p.stdout.ReadString('\n')
		if err != nil {
			return
		}
		line = strings.TrimRight(line, "\r\n")
		if !isJSONLine(line) {
			p.mu.Lock()
			p.pending = append(p.pending, line)
			p.mu.Unlock()
			continue
		}
		raw := json.RawMessage(strings.TrimSpace(line))
		if parseResponseType(raw) == "ready" {
			p.readyOnce.Do(func() { close(p.ready) })
			return
		}
		p.mu.Lock()
		p.pending = append(p.pending, line)
		p.mu.Unlock()
	}
}

func (p *Process) WaitReady(ctx context.Context) error {
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-p.exitDone:
		p.exitMu.Lock()
		err := p.exitErr
		p.exitMu.Unlock()
		return fmt.Errorf("process exited before ready: %w", err)
	case <-p.ready:
		return nil
	}
}

func (p *Process) Send(ctx context.Context, cmd map[string]any) (json.RawMessage, error) {
	select {
	case <-p.exitDone:
		return nil, fmt.Errorf("process has exited")
	default:
	}

	p.sendMu.Lock()
	defer p.sendMu.Unlock()

	select {
	case <-p.exitDone:
		return nil, fmt.Errorf("process has exited")
	default:
	}

	payload, err := json.Marshal(cmd)
	if err != nil {
		return nil, fmt.Errorf("marshal command: %w", err)
	}

	p.mu.Lock()
	_, werr := io.WriteString(p.stdin, string(payload)+"\n")
	p.mu.Unlock()
	if werr != nil {
		return nil, fmt.Errorf("write stdin: %w", werr)
	}

	type readResult struct {
		raw json.RawMessage
		err error
	}
	readCh := make(chan readResult, 1)

	go func() {
		for {
			var line string
			var rerr error
			p.mu.Lock()
			if len(p.pending) > 0 {
				line = p.pending[0]
				p.pending = p.pending[1:]
				p.mu.Unlock()
			} else {
				p.mu.Unlock()
				line, rerr = p.stdout.ReadString('\n')
			}
			if rerr != nil {
				readCh <- readResult{err: fmt.Errorf("read stdout: %w", rerr)}
				return
			}
			if !isJSONLine(line) {
				continue
			}
			readCh <- readResult{raw: json.RawMessage(strings.TrimSpace(line))}
			return
		}
	}()

	select {
	case <-ctx.Done():
		return nil, ctx.Err()
	case <-p.exitDone:
		return nil, fmt.Errorf("process has exited")
	case r := <-readCh:
		if r.err != nil {
			return nil, r.err
		}
		return r.raw, nil
	}
}

func (p *Process) Kill() error {
	if p.cmd.Process == nil {
		return nil
	}
	if err := p.cmd.Process.Signal(syscall.SIGTERM); err != nil {
		return fmt.Errorf("sigterm: %w", err)
	}
	timer := time.NewTimer(3 * time.Second)
	defer timer.Stop()
	select {
	case <-p.exitDone:
		return nil
	case <-timer.C:
	}
	if p.IsAlive() {
		if err := p.cmd.Process.Kill(); err != nil {
			return fmt.Errorf("kill: %w", err)
		}
	}
	return nil
}

func (p *Process) Wait() error {
	return <-p.done
}

func (p *Process) PID() int {
	return p.pid
}

func (p *Process) IsAlive() bool {
	select {
	case <-p.exitDone:
		return false
	default:
		return true
	}
}
