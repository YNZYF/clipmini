// Stage up to 200 ms of real input before writing an audio packet, so a late WASAPI delivery can still be placed at its capture time. This is buffering time, not a fixed A/V offset.
const INT64 rate=GetAudioOptions()->GetAudioSamplesPerSecond();
const INT64 channels=GetAudioOptions()->GetAudioChannels();
if (rate<=0 || channels<=0 || GetAudioOptions()->GetAudioBitsPerSample()!=16) return MixAudioSamples(audioSamples);
LARGE_INTEGER freq{},ticks{};QueryPerformanceFrequency(&freq);QueryPerformanceCounter(&ticks);
const INT64 qpc=(ticks.QuadPart/freq.QuadPart)*10000000LL+(ticks.QuadPart%freq.QuadPart)*10000000LL/freq.QuadPart;
if (!m_QyClockOrigin100 || !m_TimelineManager->isMediaClockPaused()) m_QyClockOrigin100=qpc-start100Nanos;
const INT64 end=upto>=0?upto:(std::max)(0LL,m_TimelineManager->GetNextVideoFrameStartPosition()-2000000LL);
const INT64 first=m_TimelineManager->GetRenderedAudioFrameCount();
const INT64 wanted=end*rate/10000000LL-first;
if(wanted<=0 || wanted>15*rate) return MixAudioSamples(audioSamples);
const INT64 stampStart=m_QyClockOrigin100+(first*10000000LL+rate/2)/rate;
const size_t count=static_cast<size_t>(wanted), frameBytes=static_cast<size_t>(channels)*2;
for(auto* src:m_AudioCaptures){
 if(!src->IsCapturing()) continue;
 std::vector<BYTE> out(count*frameBytes,0);
 INT64 head=src->QyFirstStamp();
 const bool timed=head>0 && std::llabs(head-stampStart)<40000000LL;
 if(timed && head<stampStart-20000LL){UINT64 drop=0;src->GetRecordedBytesByDuration((std::min)(stampStart-head,src->GetQueuedDuration100Nanos()),&drop);head=src->QyFirstStamp();}
 const size_t prefix=(timed&&head>stampStart)?static_cast<size_t>((std::min)(wanted,((head-stampStart)*rate+5000000LL)/10000000LL)):0;
 if(prefix<count){
  UINT64 stamp=0;
  const INT64 span=((count-prefix)*10000000ULL+rate/2)/rate;
  auto pcm=src->GetRecordedBytesByDuration(span,&stamp);
  const size_t usable=(std::min)((count-prefix)*frameBytes,pcm.size());
  if(usable)memcpy(out.data()+prefix*frameBytes,pcm.data(),usable);
  if(stamp && (!qpcTimestamp||stamp<qpcTimestamp))qpcTimestamp=stamp;
 }
 audioSamples.emplace(src,std::move(out));
}