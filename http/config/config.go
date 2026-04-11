package config

import (
	"bufio"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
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

// loadEnvFile reads a .env file and sets environment variables that are not already defined.
func loadEnvFile(path string) {
	f, err := os.Open(path)
	if err != nil {
		return
	}
	defer f.Close()

	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		key, val, ok := strings.Cut(line, "=")
		if !ok {
			continue
		}
		key = strings.TrimSpace(key)
		val = strings.TrimSpace(val)
		// strip surrounding quotes
		if len(val) >= 2 && ((val[0] == '"' && val[len(val)-1] == '"') || (val[0] == '\'' && val[len(val)-1] == '\'')) {
			val = val[1 : len(val)-1]
		}
		val = os.ExpandEnv(val)
		// existing env vars take precedence
		if _, exists := os.LookupEnv(key); !exists {
			os.Setenv(key, val)
		}
	}
}

func Load() *Config {
	// Try .env next to the binary first, then project root
	loadEnvFile(".env")
	loadEnvFile("../.env")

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
