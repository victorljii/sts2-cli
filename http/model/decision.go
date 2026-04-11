package model

import "encoding/json"

type Decision struct {
	Type     string          `json:"type"`
	Decision string          `json:"decision"`
	Player   *Player         `json:"player,omitempty"`
	Context  *RunContext     `json:"context,omitempty"`
	Raw      json.RawMessage `json:"-"`
}

func (d *Decision) UnmarshalJSON(data []byte) error {
	d.Raw = append(json.RawMessage(nil), data...)
	var aux struct {
		Type     string      `json:"type"`
		Decision string      `json:"decision"`
		Player   *Player     `json:"player,omitempty"`
		Context  *RunContext `json:"context,omitempty"`
	}
	if err := json.Unmarshal(data, &aux); err != nil {
		return err
	}
	d.Type = aux.Type
	d.Decision = aux.Decision
	d.Player = aux.Player
	d.Context = aux.Context
	return nil
}

type MapChoice struct {
	Col  int    `json:"col"`
	Row  int    `json:"row"`
	Type string `json:"type"`
}

type EventOption struct {
	Index       int    `json:"index"`
	Title       string `json:"title"`
	Description string `json:"description"`
	IsLocked    bool   `json:"is_locked"`
}

type RestOption struct {
	OptionID  string `json:"option_id"`
	IsEnabled bool   `json:"is_enabled"`
}

type ShopCard struct {
	Card
	Price int `json:"price"`
}

type ShopRelic struct {
	Relic
	Price int `json:"price"`
}

type ShopPotion struct {
	Potion
	Price int `json:"price"`
}
