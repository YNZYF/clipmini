// Drive both WASAPI sources from the cumulative presentation time.
// Keep at most 10 ms of normal scheduling jitter. Catch up by smoothly
// compressing a small surplus, never by dropping a channel or a full packet.
const auto rate = GetAudioOptions()->GetAudioSamplesPerSecond();
const auto channels = GetAudioOptions()->GetAudioChannels();
const INT64 endTime = m_TimelineManager->GetNextVideoFrameStartPosition();
const INT64 wanted = endTime * rate / 10000000LL - m_TimelineManager->GetRenderedAudioFrameCount();
if (wanted <= 0 || wanted > 15LL * rate || GetAudioOptions()->GetAudioBitsPerSample() != 16)
    return MixAudioSamples(audioSamples);
const auto count = static_cast<size_t>(wanted);
const INT64 span = (wanted * 10000000LL + rate/2) / rate;
for (auto* source : m_AudioCaptures) {
    if (!source->IsCapturing()) continue;
    INT64 extra = source->GetQueuedDuration100Nanos() - span - 100000LL;
    // After a discontinuity, don't replay stale audio into the current picture.
    if (extra > 250000LL) {
        UINT64 staleStamp = 0;
        source->GetRecordedBytesByDuration(extra, &staleStamp);
        extra = 0;
    }
    const INT64 correction = extra > 0 ? (std::min)(extra, span/100) : 0;
    UINT64 stamp = 0;
    auto bytes = source->GetRecordedBytesByDuration(span + correction, &stamp);
    if (stamp && (!qpcTimestamp || stamp < qpcTimestamp)) qpcTimestamp = stamp;
    const size_t frames = bytes.size() / (channels * sizeof(short));
    if (frames > count && count > 1) {
        auto* pcm = reinterpret_cast<short*>(bytes.data());
        for (size_t i = 0; i < count; ++i) {
            const double pos = static_cast<double>(i)*(frames-1)/(count-1);
            const size_t left = (std::min)(static_cast<size_t>(pos),frames-1);
            const size_t right = (std::min)(left+1,frames-1);
            for (size_t ch = 0; ch < channels; ++ch) {
                const double a = pcm[left*channels+ch], b = pcm[right*channels+ch];
                pcm[i*channels+ch] = static_cast<short>(a+(b-a)*(pos-left));
            }
        }
    }
    bytes.resize(count*channels*sizeof(short),0);
    audioSamples.emplace(source,std::move(bytes));
}
