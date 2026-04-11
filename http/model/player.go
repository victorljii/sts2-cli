package model

type Player struct {
	Name     string   `json:"name"`
	HP       int      `json:"hp"`
	MaxHP    int      `json:"max_hp"`
	Block    int      `json:"block"`
	Gold     int      `json:"gold"`
	Relics   []Relic  `json:"relics,omitempty"`
	Potions  []Potion `json:"potions,omitempty"`
	Deck     []Card   `json:"deck,omitempty"`
	DeckSize int      `json:"deck_size,omitempty"`
}

type Card struct {
	ID       string         `json:"id"`
	Name     string         `json:"name"`
	Cost     int            `json:"cost"`
	Type     string         `json:"type"`
	Stats    map[string]any `json:"stats,omitempty"`
	Keywords []string       `json:"keywords,omitempty"`
}

type Relic struct {
	ID          string `json:"id"`
	Name        string `json:"name"`
	Description string `json:"description,omitempty"`
}

type Potion struct {
	ID          string `json:"id"`
	Name        string `json:"name"`
	Description string `json:"description,omitempty"`
}

type Enemy struct {
	ID     string  `json:"id"`
	Name   string  `json:"name"`
	HP     int     `json:"hp"`
	MaxHP  int     `json:"max_hp"`
	Block  int     `json:"block"`
	Intent string  `json:"intent,omitempty"`
	Powers []Power `json:"powers,omitempty"`
}

type Power struct {
	ID          string `json:"id"`
	Name        string `json:"name"`
	Amount      int    `json:"amount"`
	Description string `json:"description,omitempty"`
}
