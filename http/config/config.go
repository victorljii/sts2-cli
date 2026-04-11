package config

import (
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"time"
)

type Config struct {
	Port           int
	DotnetPath     string
	ProjectPath    string
	WorkDir        string
	GameDir        string
	CommandTimeout time.Duration
	SaveDir        string
	LogDir         string
}

func Load() *Config {
	c := &Config{
		Port:           10086,
		DotnetPath:     "dotnet",
		ProjectPath:    "src/Sts2Headless/Sts2Headless.csproj",
		GameDir:        os.Getenv("STS2_GAME_DIR"),
		CommandTimeout: 30 * time.Second,
		SaveDir:        "saves",
		LogDir:         "logs",
	}
	if v := os.Getenv("STS2_BRIDGE_PORT"); v != "" {
		if p, err := strconv.Atoi(v); err == nil {
			c.Port = p
		}
	}
	wd, err := os.Getwd()
	if err != nil {
		c.WorkDir = "."
	} else if filepath.Base(wd) == "http" {
		c.WorkDir = filepath.Dir(wd)
	} else {
		c.WorkDir = wd
	}
	if v := os.Getenv("STS2_COMMAND_TIMEOUT"); v != "" {
		if d, err := time.ParseDuration(v); err == nil {
			c.CommandTimeout = d
		}
	}
	return c
}

func (c *Config) Validate() error {
	if c.GameDir == "" {
		return fmt.Errorf("STS2_GAME_DIR is required")
	}
	if c.Port < 1 || c.Port > 65535 {
		return fmt.Errorf("invalid port: %d", c.Port)
	}
	if c.CommandTimeout <= 0 {
		return fmt.Errorf("invalid command timeout: %v", c.CommandTimeout)
	}
	return nil
}
