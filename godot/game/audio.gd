extends AudioStreamPlayer

const NOTES = {"cast":[165,110], "dash":[480,790], "pierce":[980,610], "hurt":[145,85],
		"gift":[440,659,880], "win":[440,554,659,880,1109], "enter":[330,494,659]}
var bank := {}


func _ready() -> void:
	volume_db = -15
	for cue in NOTES:
		var clip := AudioStreamWAV.new()
		clip.format = AudioStreamWAV.FORMAT_16_BITS
		clip.mix_rate = 22050
		var samples := PackedByteArray()
		var length := 2450 if NOTES[cue].size() >= 3 else 1550
		samples.resize(2 * length * NOTES[cue].size())
		var offset := 0
		for note in NOTES[cue]:
			for i in length:
				var wave := sin(TAU * note * i / clip.mix_rate)
				var envelope := sin(PI * i / length) * exp(-2.0 * i / length)
				samples.encode_s16(offset, int(30000 * wave * envelope))
				offset += 2
		clip.data = samples
		bank[cue] = clip


func cue(name_id: String) -> void:
	stream = bank[name_id]
	play()
