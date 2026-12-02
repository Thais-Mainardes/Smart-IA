package br.com.smartstock.compras.seguranca;

import java.time.Clock;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebConfig implements WebMvcConfigurer {

    private final ObjectMapper json;
    private final Jwt jwt;
    private final String[] origens;

    public WebConfig(ObjectMapper json,
                     @Value("${SECRET_KEY:}") String segredo,
                     @Value("${smartstock.origens-permitidas:http://localhost:5173,http://127.0.0.1:5500}") String[] origens) {
        this.json = json;
        this.jwt = new Jwt(segredo, json, Clock.systemUTC());
        this.origens = origens;
    }

    @Bean
    public Jwt jwt() {
        return jwt;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registro) {
        registro.addInterceptor(new AutenticacaoInterceptor(jwt, json))
                .addPathPatterns("/api/**")
                .excludePathPatterns("/api/compras/saude");
    }

    @Override
    public void addCorsMappings(CorsRegistry registro) {
        registro.addMapping("/api/**")
                .allowedOrigins(origens)
                .allowedMethods("GET", "POST", "OPTIONS")
                .allowedHeaders("Content-Type", "Authorization");
    }
}
