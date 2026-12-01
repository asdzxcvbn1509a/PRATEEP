using UnityEngine;

/// <summary>Gentle candle/lantern flicker for point lights (Perlin noise on intensity).</summary>
[RequireComponent(typeof(Light))]
public class LightFlicker : MonoBehaviour
{
    [Range(0f, 1f)] public float amount = 0.18f;
    public float speed = 3.5f;

    Light lamp;
    float baseIntensity;
    float seed;

    void Awake()
    {
        lamp = GetComponent<Light>();
        baseIntensity = lamp.intensity;
        seed = Random.value * 100f;
    }

    void Update()
    {
        float n = Mathf.PerlinNoise(seed, Time.time * speed) - 0.5f;
        lamp.intensity = baseIntensity * (1f + amount * 2f * n);
    }
}
