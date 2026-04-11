package model

type RunContext struct {
	Act      int    `json:"act"`
	ActName  string `json:"act_name,omitempty"`
	Floor    int    `json:"floor"`
	RoomType string `json:"room_type,omitempty"`
	Boss     *Boss  `json:"boss,omitempty"`
}

type Boss struct {
	ID   string `json:"id"`
	Name string `json:"name"`
}
